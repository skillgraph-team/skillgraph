"""A person confirms a skill (M11.12, D-040, docs/design/assessments.md §8): the only way a
skill becomes `assessed`.

Who: members of a **verified employer or university** (`require_checker`). Whom: a
student who shares their profile, named by the organization's candidate code (M14.3,
`resolve`): the organization never needs the student's identity to confirm.

- `assessment_kit(user, org_id, skill_id)`: SkillGraph's assessments for a skill, for the
  checker: every approved quiz question with its answer key and explanation (en, fr), and
  the practical task (statement, template repository). How they check is up to them.
- `attempts(user, org_id, code, skill_id)`: the student's finished self-test attempts at
  that skill (answers chosen, right or wrong, or the repository submitted), **only if the
  student agreed** (`set_attempts_consent`; `AttemptsNotSharedError` otherwise). Audited
  `attempts_viewed`.
- `confirm(user, org_id, code, skill_id, assessment_id)`: one `sources` row of kind
  `confirmation` for the student (who, which organization, which assessment,
  when), then it is brought into the student's profile (`add_rules_only_source`): a
  rules-built profile is rebuilt; an agent-built one keeps the agents' judgements and
  only the confirmed skill is recomputed. Its finder
  (`confirmation_findings`, app/services/confirmation_evidence.py) gives one
  `assessment` evidence record, judged supporting (`assessment_confirmed`) by the rules,
  never an agent: the skill becomes `assessed`.
  The student sees it among their sources and in the skill's evidence ("Assessed ·
  confirmed by <organization> · <date>") and can delete it like any source, which
  removes `assessed`. One confirmation per organization and skill
  (`AlreadyConfirmedError`). Audited `skill_confirmed`.

Flushes but never commits.
"""

import uuid
from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.assessments.practical import task_for_skill
from app.auth.permissions import NotAllowedError, require_member, require_verified
from app.db.models import (
    Assessment,
    AssessmentAnswer,
    AssessmentAttempt,
    AssessmentQuestion,
    Organization,
    Profile,
    Source,
    User,
)
from app.services import audit
from app.services.candidates import resolve

CHECKER_KINDS = ("employer", "university")


class AttemptsNotSharedError(Exception):
    code = "attempts_not_shared"


class AlreadyConfirmedError(Exception):
    code = "already_confirmed"


class AssessmentNotFoundError(Exception):
    code = "not_found"


class QuestionKey(BaseModel):
    id: uuid.UUID
    difficulty: str
    prompt: dict[str, str]
    options: dict[str, list[str]]
    correct_option: int
    explanation: dict[str, str]


class TaskKey(BaseModel):
    title: dict[str, str]
    statement: dict[str, str]
    template_repo: str
    hours: int


class AssessmentKit(BaseModel):
    skill_id: str
    assessments: list[dict[str, Any]]
    """`{id, format}` of each assessment for the skill (to name in `confirm`)."""
    questions: list[QuestionKey]
    task: TaskKey | None


class AttemptAnswer(BaseModel):
    prompt: dict[str, str]
    chosen_option: int | None
    correct: bool | None


class AttemptView(BaseModel):
    format: str
    finished_at: datetime | None
    score: int | None
    max_score: int
    passed: bool | None
    answers: list[AttemptAnswer]
    repo: str | None


class ConfirmationView(BaseModel):
    source_id: uuid.UUID
    skill_id: str
    organization: str
    confirmed_at: datetime


class AttemptsConsent(BaseModel):
    consented_at: datetime | None


def require_checker(session: Session, user: User, org_id: uuid.UUID) -> Organization:
    require_member(session, user, org_id)
    org = session.get_one(Organization, org_id)
    require_verified(org)
    if org.kind not in CHECKER_KINDS:
        raise NotAllowedError(org_id)
    return org


def assessment_kit(session: Session, user: User, org_id: uuid.UUID, skill_id: str) -> AssessmentKit:
    require_checker(session, user, org_id)
    assessments = list(session.scalars(select(Assessment).where(Assessment.skill_id == skill_id)))
    questions = session.scalars(
        select(AssessmentQuestion)
        .where(
            AssessmentQuestion.assessment_id.in_([a.id for a in assessments]),
            AssessmentQuestion.status == "approved",
        )
        .order_by(AssessmentQuestion.difficulty, AssessmentQuestion.created_at)
    )
    task = task_for_skill(skill_id)
    return AssessmentKit(
        skill_id=skill_id,
        assessments=[{"id": str(a.id), "format": a.format} for a in assessments],
        questions=[
            QuestionKey(
                id=q.id, difficulty=q.difficulty,
                prompt={"en": q.prompt_en, "fr": q.prompt_fr},
                options={"en": q.options_en, "fr": q.options_fr},
                correct_option=q.correct_option,
                explanation={"en": q.explanation_en, "fr": q.explanation_fr},
            )
            for q in questions
        ],
        task=TaskKey(
            title={"en": task.en.title, "fr": task.fr.title},
            statement={"en": task.en.statement, "fr": task.fr.statement},
            template_repo=task.template_repo, hours=task.hours,
        ) if task else None,
    )  # fmt: skip


def attempts(
    session: Session, user: User, org_id: uuid.UUID, code: str, skill_id: str, *, secret: str
) -> list[AttemptView]:
    require_checker(session, user, org_id)
    student_id = resolve(session, org_id, code, secret=secret)
    consent = session.scalar(
        select(Profile.attempts_consent_at).where(Profile.user_id == student_id)
    )
    if consent is None:
        raise AttemptsNotSharedError(code)
    rows = session.execute(
        select(AssessmentAttempt, Assessment)
        .join(Assessment, Assessment.id == AssessmentAttempt.assessment_id)
        .where(
            AssessmentAttempt.user_id == student_id,
            Assessment.skill_id == skill_id,
            AssessmentAttempt.finished_at.is_not(None),
        )
        .order_by(AssessmentAttempt.finished_at.desc())
    ).all()
    out = []
    for attempt, assessment in rows:
        answers = session.execute(
            select(AssessmentAnswer, AssessmentQuestion)
            .join(AssessmentQuestion, AssessmentQuestion.id == AssessmentAnswer.question_id)
            .where(AssessmentAnswer.attempt_id == attempt.id)
            .order_by(AssessmentAnswer.position)
        ).all()
        out.append(
            AttemptView(
                format=assessment.format, finished_at=attempt.finished_at, score=attempt.score,
                max_score=attempt.max_score, passed=attempt.passed,
                answers=[
                    AttemptAnswer(prompt={"en": q.prompt_en, "fr": q.prompt_fr},
                                  chosen_option=a.chosen_option, correct=a.correct)
                    for a, q in answers
                ],
                repo=attempt.details.get("repo"),
            )
        )  # fmt: skip
    audit.record(session, "attempts_viewed", actor=user.id, organization=org_id,
                 target=student_id, details={"code": code, "skill_id": skill_id})  # fmt: skip
    return out


def confirm(
    session: Session,
    user: User,
    org_id: uuid.UUID,
    code: str,
    skill_id: str,
    assessment_id: uuid.UUID,
    *,
    secret: str,
) -> ConfirmationView:
    from app.services.skill_profile import add_rules_only_source  # here: it imports us

    org = require_checker(session, user, org_id)
    student_id = resolve(session, org_id, code, secret=secret)
    assessment = session.get(Assessment, assessment_id)
    if assessment is None or assessment.skill_id != skill_id:
        raise AssessmentNotFoundError(assessment_id)
    for source in session.scalars(
        select(Source).where(Source.user_id == student_id, Source.kind == "confirmation")
    ):
        if source.details.get("organization_id") == str(org_id) and (
            source.details.get("skill_id") == skill_id
        ):
            raise AlreadyConfirmedError(skill_id)
    now = datetime.now(UTC)
    source = Source(
        user_id=student_id,
        kind="confirmation",
        title=org.name,
        details={
            "skill_id": skill_id,
            "assessment_id": str(assessment_id),
            "organization_id": str(org_id),
            "organization": org.name,
            "confirmed_by": str(user.id),
            "confirmed_at": now.isoformat(),
        },
    )
    session.add(source)
    session.flush()
    audit.record(session, "skill_confirmed", actor=user.id, organization=org_id,
                 target=student_id, details={"code": code, "skill_id": skill_id,
                                             "assessment_id": str(assessment_id)})  # fmt: skip
    add_rules_only_source(session, session.get_one(User, student_id), source, cause="assessment")
    return ConfirmationView(
        source_id=source.id, skill_id=skill_id, organization=org.name, confirmed_at=now
    )


def get_attempts_consent(session: Session, user: User) -> AttemptsConsent:
    consent = session.scalar(select(Profile.attempts_consent_at).where(Profile.user_id == user.id))
    return AttemptsConsent(consented_at=consent)


def set_attempts_consent(session: Session, user: User, consent: bool) -> AttemptsConsent:
    from app.services.profiles import get_or_create_profile

    profile = get_or_create_profile(session, user)
    profile.attempts_consent_at = datetime.now(UTC) if consent else None
    session.flush()
    return AttemptsConsent(consented_at=profile.attempts_consent_at)
