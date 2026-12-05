"""Self-tests in next steps (M11.10, D-040). Needs the test database; no network.

A next step for a gap names the skill's self-test only when one exists and can start
(enough questions), and only while the user hasn't passed it yet. It's looked up when
the report is read, so it never names a quiz that doesn't exist, and the agents' words
are untouched.
"""

from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy.orm import Session

from app.db.models import Assessment, User
from app.services.assessments import recommendable_self_tests
from app.services.matches import get_match
from app.services.report import latest_report
from tests.db import factories as f
from tests.services.test_self_test_evidence import make_quiz


def gap(skill_id: str) -> dict[str, Any]:
    return {"skill_id": skill_id, "importance": "required", "kind": "missing", "raw_text": skill_id}


def recommendation(skill_id: str) -> dict[str, Any]:
    return {
        "skill_id": skill_id,
        "priority": 1,
        "importance": "required",
        "kind": "missing",
        "project_idea": None,
        "how_to_show": None,
        "resources": [],
        "written_by": "rules",
    }


def report_run(session: Session, user: User, skill_ids: list[str]) -> None:
    posting = f.make_opportunity(session)
    f.make_run(
        session,
        user,
        workflow="find_internships",
        status="succeeded",
        finished_at=datetime.now(UTC),
        result={
            "language": "en",
            "postings_considered": 1,
            "read_by_agent": [],
            "matches": [
                {
                    "opportunity_id": str(posting.id),
                    "title": posting.title,
                    "category": "partial",
                    "score": 0.5,
                    "requirements_by": "rules",
                    "explained_by": "rules",
                    "headline": None,
                    "rechecked": [],
                    "gaps": [gap(s) for s in skill_ids],
                    "recommendations": [recommendation(s) for s in skill_ids],
                    "advised_by": "rules",
                }
            ],
        },
    )


def finished_attempt(session: Session, user: User, quiz: Assessment, *, passed: bool) -> None:
    now = datetime.now(UTC)
    f.make_attempt(
        session,
        user,
        quiz,
        started_at=now - timedelta(days=3),
        deadline_at=now - timedelta(days=3) + timedelta(minutes=9),
        finished_at=now - timedelta(days=3) + timedelta(minutes=5),
        score=6 if passed else 1,
        passed=passed,
    )


def test_only_quizzes_that_can_start_and_arent_passed_are_recommended(
    db_session: Session,
) -> None:
    user = f.make_user(db_session)
    ready = make_quiz(db_session, "ready-skill")
    passed = make_quiz(db_session, "passed-skill")
    failed = make_quiz(db_session, "failed-skill")
    thin = f.make_assessment(db_session, f.make_skill(db_session, id="thin-skill"))
    f.make_question(db_session, thin)
    finished_attempt(db_session, user, passed, passed=True)
    finished_attempt(db_session, user, failed, passed=False)

    found = recommendable_self_tests(db_session, user)

    assert found == {"ready-skill": ready.id, "failed-skill": failed.id}


def test_the_report_names_the_self_test_for_a_gap_that_has_one(db_session: Session) -> None:
    user = f.make_user(db_session)
    quiz = make_quiz(db_session, "ready-skill")
    f.make_skill(db_session, id="no-quiz-skill")
    report_run(db_session, user, ["ready-skill", "no-quiz-skill"])

    report = latest_report(db_session, user).report

    assert report is not None
    steps = {r.skill_id: r.self_test_id for r in report.matches[0].recommendations}
    assert steps == {"ready-skill": quiz.id, "no-quiz-skill": None}


def test_once_the_self_test_is_passed_the_report_stops_naming_it(db_session: Session) -> None:
    user = f.make_user(db_session)
    quiz = make_quiz(db_session, "ready-skill")
    report_run(db_session, user, ["ready-skill"])
    finished_attempt(db_session, user, quiz, passed=True)

    report = latest_report(db_session, user).report

    assert report is not None
    assert report.matches[0].recommendations[0].self_test_id is None


def test_a_match_detail_names_the_self_test_too(db_session: Session) -> None:
    user = f.make_user(db_session)
    quiz = make_quiz(db_session, "ready-skill")
    posting = f.make_opportunity(db_session)
    f.make_match(
        db_session,
        user,
        posting,
        details={"skills": []},
        recommendations=[recommendation("ready-skill")],
    )

    detail = get_match(db_session, user, posting.id)

    assert detail.recommendations[0]["self_test_id"] == str(quiz.id)
