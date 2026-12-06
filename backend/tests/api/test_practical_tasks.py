"""Practical tasks through the API (M11.6, D-021, D-040). Needs the test database; GitHub
answers are the recorded ones of the M11.2 spike (tests/fixtures/github/practical_tasks.json),
so the student's profile uses the spike's GitHub account, `skillgraph-team`.

- The skill lists its practical task; starting gives the statement in the chosen
  language, the template to copy, 7 days, no questions.
- A correct solution passes and becomes self-test evidence (claimed, never assessed); a
  wrong one fails and can be checked again; edited tests fail although GitHub was green;
  someone else's repo fails.
- No GitHub account or consent → `github_consent_required`. Answers to a task or a repo
  for a quiz → `wrong_assessment_format`. GitHub's rate limit → 429.
- After 7 days: incomplete if never checked, otherwise not passed.
"""

import uuid
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.assessments import get_check_github_client
from app.assessments.practical import load_tasks
from app.db.models import AssessmentAttempt, Profile, Skill, User
from app.main import app
from app.skills.taxonomy import load_taxonomy
from tests.api.test_profile import error_code, sign_up
from tests.assessments.test_submission_check import OWNER, PracticalGitHub
from tests.db import factories as f

EMAIL = "coder@example.com"


@pytest.fixture
def github(tmp_path: Path) -> Iterator[PracticalGitHub]:
    fake = PracticalGitHub()
    app.dependency_overrides[get_check_github_client] = lambda: fake.client(
        tmp_path, cache_seconds=0
    )
    yield fake
    app.dependency_overrides.pop(get_check_github_client, None)


@pytest.fixture
def student(client: TestClient, db_session: Session, github: PracticalGitHub) -> TestClient:
    load_taxonomy(db_session)
    load_tasks(db_session)
    sign_up(client, EMAIL)
    set_github(db_session, OWNER, consent=True)
    return client


def set_github(session: Session, username: str | None, *, consent: bool) -> None:
    user = session.scalars(select(User).where(User.email == EMAIL)).one()
    profile = session.scalar(select(Profile).where(Profile.user_id == user.id))
    if profile is None:
        profile = f.make_profile(session, user)
    profile.github_username = username
    profile.github_consent_at = datetime.now(UTC) if consent else None
    session.flush()


def task_of(client: TestClient, skill_id: str = "python") -> dict[str, Any]:
    listed = client.get("/assessments", params={"skill_id": skill_id}).json()
    return next(a for a in listed if a["format"] == "practical_task")


def start(client: TestClient, language: str = "en") -> dict[str, Any]:
    response = client.post(
        f"/assessments/{task_of(client)['id']}/attempts", json={"content_language": language}
    )
    assert response.status_code == 201, response.text
    return response.json()  # type: ignore[no-any-return]


def check(client: TestClient, attempt: dict[str, Any], case: str) -> Any:
    return client.post(
        f"/assessments/attempts/{attempt['id']}/check",
        json={"repo": f"{OWNER}/spike-submission-{case}"},
    )


def test_the_skill_lists_its_practical_task(student: TestClient) -> None:
    task = task_of(student)
    assert task["available"] is True
    assert (task["question_count"], task["pass_mark"]) == (5, 5)
    assert task["time_limit_seconds"] == 7 * 24 * 3600
    assert task["attempts_allowed"] == 2


def test_starting_gives_the_task_in_the_chosen_language(student: TestClient) -> None:
    attempt = start(student, "fr")

    assert attempt["format"] == "practical_task" and attempt["questions"] == []
    task = attempt["task"]
    assert task["title"] == "Écrire une fonction slugify"
    assert task["template_url"] == "https://github.com/skillgraph-team/spike-task-slugify"
    assert task["student_files"] == ["solution.py"]
    assert task["last_check"] is None
    started = datetime.fromisoformat(attempt["started_at"])
    assert datetime.fromisoformat(attempt["deadline_at"]) - started == timedelta(days=7)


def test_a_correct_solution_passes_and_becomes_self_test_evidence(student: TestClient) -> None:
    attempt = start(student)

    response = check(student, attempt, "passing")

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["state"] == "finished"
    assert body["result"]["passed"] is True and body["result"]["score"] == 5
    assert body["task"]["last_check"]["state"] == "passed"
    [python] = [s for s in student.get("/skills").json() if s["skill_id"] == "python"]
    assert python["status"] == "claimed"  # a self-test is a claim, never "assessed" (D-040)
    assert [(e["type"], e["quote"]) for e in python["evidence"]] == [
        ("self_test", "Practical task 5/5")
    ]


def test_a_wrong_solution_fails_and_can_be_checked_again(student: TestClient) -> None:
    attempt = start(student)

    failed = check(student, attempt, "failing").json()
    assert failed["state"] == "in_progress"
    assert (failed["task"]["last_check"]["state"], failed["task"]["last_check"]["reason"]) == (
        "failed",
        "tests_failed",
    )
    assert failed["task"]["repo"] == f"{OWNER}/spike-submission-failing"

    fixed = check(student, attempt, "passing").json()
    assert fixed["result"]["passed"] is True


def test_edited_tests_fail_although_github_was_green(student: TestClient) -> None:
    body = check(student, start(student), "edited-tests").json()
    last = body["task"]["last_check"]
    assert (last["state"], last["reason"], last["files"]) == (
        "failed",
        "files_changed",
        ["tests/test_solution.py"],
    )
    assert body["state"] == "in_progress"


def test_someone_elses_repo_fails(student: TestClient, db_session: Session) -> None:
    attempt = start(student)
    set_github(db_session, "another-student", consent=True)

    body = check(student, attempt, "passing").json()

    assert body["task"]["last_check"]["reason"] == "wrong_owner"
    assert body["state"] == "in_progress"


def test_a_github_account_and_consent_are_needed(student: TestClient, db_session: Session) -> None:
    attempt = start(student)
    set_github(db_session, OWNER, consent=False)

    response = check(student, attempt, "passing")

    assert response.status_code == 409
    assert error_code(response) == "github_consent_required"


def test_answers_and_repos_only_go_to_their_own_format(
    student: TestClient, db_session: Session
) -> None:
    attempt = start(student)
    answered = student.post(f"/assessments/attempts/{attempt['id']}/submit", json={"answers": []})
    assert answered.status_code == 409
    assert error_code(answered) == "wrong_assessment_format"

    user = db_session.scalars(select(User).where(User.email == EMAIL)).one()
    quiz = f.make_assessment(db_session, db_session.get(Skill, "sql"))  # type: ignore[arg-type]
    quiz_attempt = f.make_attempt(db_session, user, quiz, finished_at=None, passed=None, score=None)
    checked = check(student, {"id": str(quiz_attempt.id)}, "passing")
    assert checked.status_code == 409
    assert error_code(checked) == "wrong_assessment_format"


def test_githubs_rate_limit_is_a_429(student: TestClient, github: PracticalGitHub) -> None:
    attempt = start(student)
    github.override(
        f"/repos/{OWNER}/spike-submission-passing",
        403,
        {"X-RateLimit-Remaining": "0", "X-RateLimit-Reset": "1893456000"},
    )

    response = check(student, attempt, "passing")

    assert response.status_code == 429
    assert error_code(response) == "github_rate_limited"


def test_after_seven_days_incomplete_if_never_checked_else_not_passed(
    student: TestClient, db_session: Session
) -> None:
    def expire(attempt_id: str) -> None:
        row = db_session.get(AssessmentAttempt, uuid.UUID(attempt_id))
        assert row is not None
        row.started_at -= timedelta(days=8)
        row.deadline_at -= timedelta(days=8)
        db_session.flush()

    never = start(student)
    expire(never["id"])
    seen = student.get(f"/assessments/attempts/{never['id']}").json()
    assert (seen["result"]["passed"], seen["result"]["incomplete"]) == (False, True)

    row = db_session.get(AssessmentAttempt, uuid.UUID(never["id"]))
    assert row is not None
    row.finished_at -= timedelta(days=2)  # type: ignore[operator]
    db_session.flush()
    tried = start(student)
    check(student, tried, "failing")
    expire(tried["id"])
    seen = student.get(f"/assessments/attempts/{tried['id']}").json()
    assert (seen["result"]["passed"], seen["result"]["incomplete"]) == (False, False)
