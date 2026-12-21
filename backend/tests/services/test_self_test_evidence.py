"""Self-test results as evidence (M11.8, D-040). Needs the test database; no network.

A finished quiz attempt becomes one `self_test` evidence record (a claim type), and the
user's profile is rebuilt with the rules (System A):
- a pass makes the skill claimed (never demonstrated or assessed) and adds confidence;
- a result that isn't a pass never lowers a skill that has other evidence;
- rebuilding the profile keeps the self-test evidence, without copies;
- an attempt that runs out of time counts as incomplete;
- repeating the same quiz uses the same source, so it counts once for confidence.
"""

from datetime import timedelta

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import (
    Assessment,
    AssessmentAttempt,
    AssessmentQuestion,
    Evidence,
    Skill,
    Source,
    User,
    UserSkill,
    UserSkillEvidence,
)
from app.services import assessments, manual_projects
from app.services.skill_profile import build_profile, list_skills
from app.skills.taxonomy import load_taxonomy
from tests.db import factories as f


def make_quiz(session: Session, skill_id: str) -> Assessment:
    """A quiz with exactly 2 questions per level; the right option is always 1."""
    skill = session.get(Skill, skill_id) or f.make_skill(session, id=skill_id)
    quiz = f.make_assessment(session, skill)
    for level in ("easy", "medium", "hard"):
        for _ in range(2):
            f.make_question(session, quiz, difficulty=level)
    return quiz


def take_quiz(
    session: Session, user: User, quiz: Assessment, right: int, language: str = "en"
) -> assessments.AttemptView:
    """Start and submit an attempt with `right` correct answers (the first ones)."""
    view, _ = assessments.start_attempt(session, user, quiz.id, language)  # type: ignore[arg-type]
    choices: dict = {}
    for index, question in enumerate(view.questions):
        key = session.get(AssessmentQuestion, question.id)
        assert key is not None
        choices[question.id] = key.correct_option if index < right else 0
    return assessments.submit_attempt(session, user, view.id, choices)


def allow_retry(session: Session, attempt_id: object) -> None:
    """Pretend the last attempt finished more than a day ago."""
    attempt = session.get(AssessmentAttempt, attempt_id)
    assert attempt is not None and attempt.finished_at is not None
    for field in ("started_at", "deadline_at", "finished_at"):
        setattr(attempt, field, getattr(attempt, field) - timedelta(days=2))
    session.flush()


def skill_row(session: Session, user: User, skill_id: str) -> UserSkill | None:
    return session.scalar(
        select(UserSkill).where(UserSkill.user_id == user.id, UserSkill.skill_id == skill_id)
    )


def self_test_evidence(session: Session, user: User) -> list[Evidence]:
    return list(
        session.scalars(
            select(Evidence).where(Evidence.user_id == user.id, Evidence.type == "self_test")
        )
    )


@pytest.fixture
def user(db_session: Session) -> User:
    load_taxonomy(db_session)
    student = f.make_user(db_session)
    f.make_profile(db_session, student)
    return student


def test_a_passed_quiz_makes_the_skill_claimed_with_its_evidence(
    db_session: Session, user: User
) -> None:
    quiz = make_quiz(db_session, "git")

    result = take_quiz(db_session, user, quiz, right=6, language="fr")

    row = skill_row(db_session, user, "git")
    assert row is not None
    assert (row.status, row.confidence) == ("claimed", "medium")
    [evidence] = self_test_evidence(db_session, user)
    assert evidence.quote == "Quiz 6/6"
    assert evidence.language == "fr"
    assert evidence.location["attempt_id"] == str(result.id)
    assert evidence.location["assessment_id"] == str(quiz.id)
    assert evidence.location["passed"] is True
    assert evidence.location["incomplete"] is False
    source = db_session.get(Source, evidence.source_id)
    assert source is not None and source.kind == "self_test"
    [view] = [s for s in list_skills(db_session, user) if s.skill_id == "git"]
    assert view.reason.code == "self_test_passed"
    assert [(e.type, e.judgement) for e in view.evidence] == [("self_test", "supports")]


def test_a_quiz_that_isnt_passed_never_lowers_a_skill(db_session: Session, user: User) -> None:
    manual_projects.add_project(
        db_session,
        user,
        {"title": "Library app", "description": "Built a REST API in Python with FastAPI."},
    )
    before = skill_row(db_session, user, "python")
    assert before is not None and before.status == "demonstrated"
    quiz = make_quiz(db_session, "python")

    take_quiz(db_session, user, quiz, right=2)

    after = skill_row(db_session, user, "python")
    assert after is not None
    assert (after.status, after.confidence) == (before.status, before.confidence)
    [evidence] = self_test_evidence(db_session, user)
    assert evidence.location["passed"] is False


def test_rebuilding_the_profile_keeps_the_self_test(db_session: Session, user: User) -> None:
    quiz = make_quiz(db_session, "git")
    take_quiz(db_session, user, quiz, right=5)

    build_profile(db_session, user)
    build_profile(db_session, user)

    row = skill_row(db_session, user, "git")
    assert row is not None and row.status == "claimed"
    assert len(self_test_evidence(db_session, user)) == 1


def test_an_attempt_that_runs_out_of_time_is_recorded_as_incomplete(
    db_session: Session, user: User
) -> None:
    quiz = make_quiz(db_session, "git")
    view, _ = assessments.start_attempt(db_session, user, quiz.id, "en")
    attempt = db_session.get(AssessmentAttempt, view.id)
    assert attempt is not None
    attempt.started_at -= timedelta(minutes=20)
    attempt.deadline_at -= timedelta(minutes=20)
    db_session.flush()

    assessments.get_attempt(db_session, user, view.id)

    [evidence] = self_test_evidence(db_session, user)
    assert evidence.location["incomplete"] is True
    [skill] = [s for s in list_skills(db_session, user) if s.skill_id == "git"]
    assert skill.evidence[0].reason_code == "self_test_incomplete"


def test_repeating_the_same_quiz_counts_once(db_session: Session, user: User) -> None:
    quiz = make_quiz(db_session, "git")
    first = take_quiz(db_session, user, quiz, right=6)
    allow_retry(db_session, first.id)
    take_quiz(db_session, user, quiz, right=6)

    row = skill_row(db_session, user, "git")
    assert row is not None and (row.status, row.confidence) == ("claimed", "medium")
    evidence = self_test_evidence(db_session, user)
    assert len(evidence) == 2
    assert len({e.source_id for e in evidence}) == 1


def _built_by_agents(session: Session, user: User) -> object:
    """Pretend the AI agents built the profile: every skill says `multi_agent`, every link
    has an explanation, and the agents judged FastAPI weaker than the rules would."""
    run = f.make_run(session, user, status="succeeded")
    for row in session.scalars(select(UserSkill).where(UserSkill.user_id == user.id)):
        row.produced_by, row.agent_run_id = "multi_agent", run.id
    for link in session.scalars(
        select(UserSkillEvidence).where(UserSkillEvidence.user_id == user.id)
    ):
        link.explanation = "The agent's explanation."
    fastapi = skill_row(session, user, "fastapi")
    assert fastapi is not None
    for link in session.scalars(
        select(UserSkillEvidence).where(UserSkillEvidence.user_skill_id == fastapi.id)
    ):
        link.judgement, link.reason_code = "weak", "mentioned_only"
    fastapi.status, fastapi.confidence = "claimed", "low"
    session.flush()
    return run.id


def test_a_self_test_keeps_an_agent_built_profile_and_updates_only_its_skill(
    db_session: Session, user: User
) -> None:
    """A finished self-test used to rebuild the whole profile with the rules, replacing
    every agent judgement. Now only the tested skill is worked out again."""
    manual_projects.add_project(
        db_session,
        user,
        {"title": "Library app", "description": "Built a REST API in Python with FastAPI."},
    )
    run_id = _built_by_agents(db_session, user)
    python_before = skill_row(db_session, user, "python")
    assert python_before is not None

    take_quiz(db_session, user, make_quiz(db_session, "python"), right=6)
    take_quiz(db_session, user, make_quiz(db_session, "git"), right=6)

    fastapi = skill_row(db_session, user, "fastapi")
    assert fastapi is not None  # untouched: still the agents' (weaker) judgement
    assert (fastapi.produced_by, fastapi.agent_run_id) == ("multi_agent", run_id)
    assert (fastapi.status, fastapi.confidence) == ("claimed", "low")
    python = skill_row(db_session, user, "python")
    assert python is not None and python.id == python_before.id
    assert (python.produced_by, python.agent_run_id) == ("multi_agent", run_id)
    links = list(
        db_session.scalars(
            select(UserSkillEvidence).where(UserSkillEvidence.user_skill_id == python.id)
        )
    )
    explained = [link.explanation for link in links]
    assert "The agent's explanation." in explained  # the agents' links stay
    assert len(links) == 2 and None in explained  # plus the self-test's, by the rules
    git = skill_row(db_session, user, "git")  # new skill: added by the rules
    assert git is not None and (git.produced_by, git.status) == ("rules", "claimed")
