"""Taking a quiz (M11.4, D-020): list a skill's assessments, start an attempt, submit it,
read the result. Rules: docs/design/assessments.md; numbers: app/assessments/rules.py.

Everything that decides a result happens here, on the server:
- **Start** draws 2 easy, 2 medium and 2 hard questions at random from the bank and stores
  them (as `assessment_answers` rows with no choice yet), with the start time and the
  deadline from the server's clock. Starting while an attempt is open gives back that one.
- **Submit** grades the choices against `correct_option`, which never leaves this module:
  the views below only say whether the student's own choice was right. A submission after
  the deadline (plus a few seconds' grace, T-328) is stored as incomplete and refused with
  `assessment_expired`.
- **Open attempts past their deadline** are closed as incomplete the next time anything
  reads them (list, start, get). There's no background job (T-329).
- **Limits** (§3): 3 attempts per assessment in a rolling 30 days, and 24 hours of waiting
  after a result that isn't a pass. Passing never blocks a retake.

Every attempt that finishes (submitted, late or timed out) becomes `self_test` evidence
and the profile is rebuilt (app/services/self_test_evidence.py, M11.8, D-040).
Practical tasks are M11.6's (only quizzes are listed and started here). Like the other
services this flushes but never commits.
"""

import random
import uuid
from datetime import UTC, datetime
from typing import Any, Literal

from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.assessments import rules
from app.assessments.practical import task_for_skill
from app.db.models import (
    Assessment,
    AssessmentAnswer,
    AssessmentAttempt,
    AssessmentQuestion,
    Skill,
    User,
)
from app.db.values import AssessmentFormat, ContentLanguage, QuestionDifficulty
from app.services.self_test_evidence import record_self_test

_random = random.SystemRandom()  # draws must not be predictable from earlier draws


# --- errors ------------------------------------------------------------------


class AssessmentError(Exception):
    """Base of the errors below; `code` is what the API sends."""

    code: str


class AssessmentNotFoundError(AssessmentError):
    """No such skill, assessment, or attempt of this user."""

    code = "not_found"


class AssessmentUnavailableError(AssessmentError):
    """The quiz's bank is too small to draw an attempt (or it isn't a quiz)."""

    code = "assessment_unavailable"


class AttemptTooSoonError(AssessmentError):
    """The last result wasn't a pass and the 24-hour wait isn't over."""

    code = "attempt_too_soon"

    def __init__(self, next_attempt_at: datetime) -> None:
        super().__init__(next_attempt_at)
        self.next_attempt_at = next_attempt_at


class AttemptLimitReachedError(AssessmentError):
    """3 attempts already started in the last 30 days."""

    code = "attempt_limit_reached"

    def __init__(self, next_attempt_at: datetime) -> None:
        super().__init__(next_attempt_at)
        self.next_attempt_at = next_attempt_at


class AttemptFinishedError(AssessmentError):
    """The attempt was already submitted (or ran out of time)."""

    code = "attempt_finished"


class InvalidAnswersError(AssessmentError):
    """An answer names a question that isn't in the attempt, or an option that doesn't exist."""

    code = "invalid_answers"


class WrongFormatError(AssessmentError):
    """Answers sent to a practical task, or a repo sent to a quiz."""

    code = "wrong_assessment_format"


class AssessmentExpiredError(AssessmentError):
    """Submitted after the deadline. The attempt has been stored as incomplete (`view`);
    the caller must still commit."""

    code = "assessment_expired"

    def __init__(self, view: "AttemptView") -> None:
        super().__init__(view.id)
        self.view = view


# --- what the API returns ----------------------------------------------------


class AssessmentSummary(BaseModel):
    """One assessment of a skill, with this user's standing.

    `next_attempt_at` is empty when an attempt can start now; `available` is false when the
    bank is too small to draw an attempt."""

    id: uuid.UUID
    skill_id: str
    format: AssessmentFormat
    available: bool
    question_count: int
    time_limit_seconds: int
    pass_mark: int
    attempts_allowed: int
    attempts_used: int
    next_attempt_at: datetime | None
    open_attempt_id: uuid.UUID | None
    last_passed_at: datetime | None


class AttemptQuestion(BaseModel):
    """One question in the content language. `chosen_option`, `correct` and `explanation`
    stay empty until the attempt is finished. Which option is right is never sent."""

    id: uuid.UUID
    position: int
    difficulty: QuestionDifficulty
    prompt: str
    options: list[str]
    chosen_option: int | None
    correct: bool | None
    explanation: str | None


class TaskView(BaseModel):
    """A practical task (M11.6), in the attempt's content language, with the last check of
    the student's repo (`last_check`: state, reason, commit, run link; app/assessments/
    submission_check.py)."""

    title: str
    statement: str
    template_repo: str
    template_url: str
    student_files: list[str]
    hours: int
    test_count: int
    repo: str | None
    last_check: dict[str, Any] | None
    checked_at: datetime | None


class AttemptResult(BaseModel):
    score: int
    max_score: int
    passed: bool
    incomplete: bool
    finished_at: datetime
    next_attempt_at: datetime | None


class AttemptView(BaseModel):
    """An attempt as the student sees it. `server_now` lets the screen's timer correct for
    a clock that's off; the deadline that counts is `deadline_at`, on the server."""

    id: uuid.UUID
    assessment_id: uuid.UUID
    skill_id: str
    format: AssessmentFormat
    content_language: ContentLanguage
    state: Literal["in_progress", "finished"]
    started_at: datetime
    deadline_at: datetime
    server_now: datetime
    time_limit_seconds: int
    pass_mark: int
    questions: list[AttemptQuestion]
    """Quizzes only; empty for a practical task."""
    task: TaskView | None = None
    """Practical tasks only."""
    result: AttemptResult | None


# --- the four operations -----------------------------------------------------


def list_assessments(
    session: Session, user: User, skill_id: str, now: datetime | None = None
) -> list[AssessmentSummary]:
    now = now or _now()
    if session.get(Skill, skill_id) is None:
        raise AssessmentNotFoundError(skill_id)
    found = session.scalars(
        select(Assessment).where(Assessment.skill_id == skill_id).order_by(Assessment.format)
    ).all()
    return [_summary(session, user, assessment, now) for assessment in found]


def start_attempt(
    session: Session,
    user: User,
    assessment_id: uuid.UUID,
    language: ContentLanguage,
    now: datetime | None = None,
) -> tuple[AttemptView, bool]:
    """Start an attempt, or give back the open one. Returns (attempt, newly created)."""
    now = now or _now()
    assessment = session.get(Assessment, assessment_id)
    if assessment is None:
        raise AssessmentNotFoundError(assessment_id)
    attempts = _attempts(session, user.id, assessment, now)
    open_attempt = _open(attempts)
    if open_attempt is not None:
        return attempt_view(session, open_attempt, assessment, now), False
    if assessment.format == "quiz":
        questions = _draw(session, assessment)
        if questions is None:
            raise AssessmentUnavailableError(assessment_id)
        deadline, max_score = now + rules.QUIZ_TIME_LIMIT, len(questions)
    else:
        task = task_for_skill(assessment.skill_id)
        if task is None:
            raise AssessmentUnavailableError(assessment_id)
        questions, deadline, max_score = [], now + rules.TASK_WINDOW, task.test_count
    _check_limits(attempts, now, assessment.format)

    attempt = AssessmentAttempt(
        user_id=user.id,
        assessment_id=assessment.id,
        content_language=language,
        started_at=now,
        deadline_at=deadline,
        max_score=max_score,
    )
    try:
        with session.begin_nested():
            session.add(attempt)
            session.flush()
            for position, question in enumerate(questions, start=1):
                session.add(
                    AssessmentAnswer(
                        attempt_id=attempt.id, question_id=question.id, position=position
                    )
                )
            session.flush()
    except IntegrityError:
        # Two starts at the same moment: the database kept only one open attempt.
        open_attempt = _open(_attempts(session, user.id, assessment, now))
        if open_attempt is None:
            raise
        return attempt_view(session, open_attempt, assessment, now), False
    return attempt_view(session, attempt, assessment, now), True


def get_attempt(
    session: Session, user: User, attempt_id: uuid.UUID, now: datetime | None = None
) -> AttemptView:
    now = now or _now()
    attempt, assessment = own_attempt(session, user, attempt_id)
    if close_if_expired(attempt, now):
        session.flush()
        record_self_test(session, user.id, assessment)
    return attempt_view(session, attempt, assessment, now)


def submit_attempt(
    session: Session,
    user: User,
    attempt_id: uuid.UUID,
    choices: dict[uuid.UUID, int | None],
    now: datetime | None = None,
) -> AttemptView:
    """Grade the attempt. Questions missing from `choices` count as unanswered (wrong)."""
    now = now or _now()
    attempt, assessment = own_attempt(session, user, attempt_id)
    if assessment.format != "quiz":
        raise WrongFormatError(attempt_id)  # practical tasks are checked, not answered
    if attempt.finished_at is not None:
        raise AttemptFinishedError(attempt_id)
    rows = _answer_rows(session, attempt)
    by_question = {answer.question_id: (answer, question) for answer, question in rows}
    for question_id, option in choices.items():
        if question_id not in by_question:
            raise InvalidAnswersError(question_id)
        question = by_question[question_id][1]
        if option is not None and not 0 <= option < len(question.options_en):
            raise InvalidAnswersError(question_id)

    for answer, question in rows:
        answer.chosen_option = choices.get(answer.question_id)
        answer.correct = answer.chosen_option == question.correct_option
    attempt.score = sum(1 for answer, _ in rows if answer.correct)
    attempt.finished_at = now
    late = now > attempt.deadline_at + rules.SUBMIT_GRACE
    attempt.incomplete = late
    attempt.passed = not late and attempt.score >= rules.QUIZ_PASS_MARK
    session.flush()
    record_self_test(session, user.id, assessment)

    view = attempt_view(session, attempt, assessment, now)
    if late:
        raise AssessmentExpiredError(view)
    return view


def recommendable_self_tests(session: Session, user: User) -> dict[str, uuid.UUID]:
    """skill id → quiz id, for the quizzes a next step may point to (M11.10): the bank is
    big enough to start one, and this user hasn't passed it yet. Read from the database
    each time, so it never names a quiz that doesn't exist (any more)."""
    counts = session.execute(
        select(
            AssessmentQuestion.assessment_id,
            AssessmentQuestion.difficulty,
            func.count(),
        )
        .where(AssessmentQuestion.status == "approved")
        .group_by(AssessmentQuestion.assessment_id, AssessmentQuestion.difficulty)
    ).all()
    per_level: dict[uuid.UUID, dict[str, int]] = {}
    for assessment_id, difficulty, n in counts:
        per_level.setdefault(assessment_id, {})[difficulty] = n
    passed = set(
        session.scalars(
            select(AssessmentAttempt.assessment_id).where(
                AssessmentAttempt.user_id == user.id, AssessmentAttempt.passed.is_(True)
            )
        )
    )
    return {
        quiz.skill_id: quiz.id
        for quiz in session.scalars(select(Assessment).where(Assessment.format == "quiz"))
        if quiz.id not in passed
        and all(
            per_level.get(quiz.id, {}).get(level, 0) >= n for level, n in rules.QUIZ_DRAW.items()
        )
    }


# --- helpers -----------------------------------------------------------------


def _now() -> datetime:
    return datetime.now(UTC)


def _attempts(
    session: Session, user_id: uuid.UUID, assessment: Assessment, now: datetime
) -> list[AssessmentAttempt]:
    """This user's attempts at this assessment, oldest first, expired ones closed."""
    attempts = list(
        session.scalars(
            select(AssessmentAttempt)
            .where(
                AssessmentAttempt.user_id == user_id,
                AssessmentAttempt.assessment_id == assessment.id,
            )
            .order_by(AssessmentAttempt.started_at)
        )
    )
    closed = [attempt for attempt in attempts if close_if_expired(attempt, now)]
    session.flush()
    if closed:
        record_self_test(session, user_id, assessment)
    return attempts


def _open(attempts: list[AssessmentAttempt]) -> AssessmentAttempt | None:
    return next((a for a in attempts if a.finished_at is None), None)


def close_if_expired(attempt: AssessmentAttempt, now: datetime) -> bool:
    """An open attempt past its deadline ends at the deadline, not passed. It's incomplete
    unless a practical task's repo was checked at least once (then it's simply not passed,
    M11.6). True if it was closed just now."""
    if attempt.finished_at is None and now > attempt.deadline_at + rules.SUBMIT_GRACE:
        attempt.finished_at = attempt.deadline_at
        attempt.score = 0
        attempt.passed = False
        attempt.incomplete = not (attempt.details or {}).get("last_check")
        return True
    return False


def _next_attempt_at(
    attempts: list[AssessmentAttempt], now: datetime, allowed: int
) -> tuple[datetime | None, bool]:
    """When the next attempt may start (empty = now), and whether the 30-day limit is why.
    `allowed`: attempts in the window (3 for a quiz, 2 for a practical task)."""
    in_window = [a for a in attempts if a.started_at > now - rules.ATTEMPT_WINDOW]
    limit_until: datetime | None = None
    if len(in_window) >= allowed:
        # The attempt that has to leave the window before there's room for one more.
        leaving = in_window[len(in_window) - allowed]
        limit_until = leaving.started_at + rules.ATTEMPT_WINDOW
    wait_until: datetime | None = None
    finished = [a for a in attempts if a.finished_at is not None]
    if finished:
        last = max(finished, key=lambda a: a.finished_at or now)
        assert last.finished_at is not None
        if not last.passed and last.finished_at + rules.WAIT_AFTER_NOT_PASSED > now:
            wait_until = last.finished_at + rules.WAIT_AFTER_NOT_PASSED
    candidates = [t for t in (limit_until, wait_until) if t is not None]
    return (max(candidates) if candidates else None), limit_until is not None


def _check_limits(attempts: list[AssessmentAttempt], now: datetime, format: str) -> None:
    next_at, limit_reached = _next_attempt_at(attempts, now, rules.attempts_allowed(format))
    if next_at is None:
        return
    if limit_reached:
        raise AttemptLimitReachedError(next_at)
    raise AttemptTooSoonError(next_at)


def _bank(session: Session, assessment: Assessment) -> dict[str, list[AssessmentQuestion]]:
    questions = session.scalars(
        select(AssessmentQuestion).where(
            AssessmentQuestion.assessment_id == assessment.id,
            AssessmentQuestion.status == "approved",  # never a pending draft (M11.9)
        )
    ).all()
    bank: dict[str, list[AssessmentQuestion]] = {level: [] for level in rules.QUIZ_DRAW}
    for question in questions:
        bank.setdefault(question.difficulty, []).append(question)
    return bank


def _can_draw(bank: dict[str, list[AssessmentQuestion]]) -> bool:
    return all(len(bank[level]) >= n for level, n in rules.QUIZ_DRAW.items())


def _draw(session: Session, assessment: Assessment) -> list[AssessmentQuestion] | None:
    """Random questions, easy first, or None if the bank is too small."""
    if assessment.format != "quiz":
        return None
    bank = _bank(session, assessment)
    if not _can_draw(bank):
        return None
    drawn: list[AssessmentQuestion] = []
    for level, n in rules.QUIZ_DRAW.items():
        drawn.extend(_random.sample(bank[level], n))
    return drawn


def _summary(
    session: Session, user: User, assessment: Assessment, now: datetime
) -> AssessmentSummary:
    attempts = _attempts(session, user.id, assessment, now)
    open_attempt = _open(attempts)
    allowed = rules.attempts_allowed(assessment.format)
    next_at, _ = _next_attempt_at(attempts, now, allowed)
    passes = [a.finished_at for a in attempts if a.passed and a.finished_at is not None]
    if assessment.format == "quiz":
        available = _can_draw(_bank(session, assessment))
        count, limit, mark = rules.QUIZ_QUESTION_COUNT, rules.QUIZ_TIME_LIMIT, rules.QUIZ_PASS_MARK
    else:  # practical task: every test must pass, within 7 days
        task = task_for_skill(assessment.skill_id)
        available = task is not None
        count = mark = task.test_count if task else 0
        limit = rules.TASK_WINDOW
    return AssessmentSummary(
        id=assessment.id,
        skill_id=assessment.skill_id,
        format=assessment.format,
        available=available,
        question_count=count,
        time_limit_seconds=int(limit.total_seconds()),
        pass_mark=mark,
        attempts_allowed=allowed,
        attempts_used=sum(1 for a in attempts if a.started_at > now - rules.ATTEMPT_WINDOW),
        next_attempt_at=None if open_attempt is not None else next_at,
        open_attempt_id=open_attempt.id if open_attempt is not None else None,
        last_passed_at=max(passes) if passes else None,
    )


def own_attempt(
    session: Session, user: User, attempt_id: uuid.UUID
) -> tuple[AssessmentAttempt, Assessment]:
    attempt = session.get(AssessmentAttempt, attempt_id)
    if attempt is None or attempt.user_id != user.id:
        raise AssessmentNotFoundError(attempt_id)
    assessment = session.get(Assessment, attempt.assessment_id)
    assert assessment is not None  # RESTRICT: an assessment with attempts can't be deleted
    return attempt, assessment


def _answer_rows(
    session: Session, attempt: AssessmentAttempt
) -> list[tuple[AssessmentAnswer, AssessmentQuestion]]:
    rows = session.execute(
        select(AssessmentAnswer, AssessmentQuestion)
        .join(AssessmentQuestion, AssessmentQuestion.id == AssessmentAnswer.question_id)
        .where(AssessmentAnswer.attempt_id == attempt.id)
        .order_by(AssessmentAnswer.position)
    ).all()
    return [(answer, question) for answer, question in rows]


def attempt_view(
    session: Session, attempt: AssessmentAttempt, assessment: Assessment, now: datetime
) -> AttemptView:
    finished = attempt.finished_at is not None
    french = attempt.content_language == "fr"
    questions = [
        AttemptQuestion(
            id=question.id,
            position=answer.position,
            difficulty=question.difficulty,
            prompt=question.prompt_fr if french else question.prompt_en,
            options=question.options_fr if french else question.options_en,
            chosen_option=answer.chosen_option if finished else None,
            correct=bool(answer.correct) if finished else None,
            explanation=(question.explanation_fr if french else question.explanation_en)
            if finished
            else None,
        )
        for answer, question in _answer_rows(session, attempt)
    ]
    result = None
    if attempt.finished_at is not None:
        attempts = _attempts(session, attempt.user_id, assessment, now)
        next_at, _ = _next_attempt_at(attempts, now, rules.attempts_allowed(assessment.format))
        result = AttemptResult(
            score=attempt.score or 0,
            max_score=attempt.max_score,
            passed=bool(attempt.passed),
            incomplete=attempt.incomplete,
            finished_at=attempt.finished_at,
            next_attempt_at=next_at,
        )
    return AttemptView(
        id=attempt.id,
        assessment_id=assessment.id,
        skill_id=assessment.skill_id,
        format=assessment.format,
        content_language=attempt.content_language,
        state="finished" if finished else "in_progress",
        started_at=attempt.started_at,
        deadline_at=attempt.deadline_at,
        server_now=now,
        time_limit_seconds=int((attempt.deadline_at - attempt.started_at).total_seconds()),
        pass_mark=rules.QUIZ_PASS_MARK if assessment.format == "quiz" else attempt.max_score,
        questions=questions,
        task=_task_view(assessment, attempt),
        result=result,
    )


def _task_view(assessment: Assessment, attempt: AssessmentAttempt) -> TaskView | None:
    task = task_for_skill(assessment.skill_id) if assessment.format == "practical_task" else None
    if task is None:
        return None
    text = task.text(attempt.content_language)
    details = attempt.details or {}
    checked = details.get("checked_at")
    return TaskView(
        title=text.title,
        statement=text.statement,
        template_repo=task.template_repo,
        template_url=f"https://github.com/{task.template_repo}",
        student_files=task.student_files,
        hours=task.hours,
        test_count=task.test_count,
        repo=details.get("repo"),
        last_check=details.get("last_check"),
        checked_at=datetime.fromisoformat(checked) if checked else None,
    )
