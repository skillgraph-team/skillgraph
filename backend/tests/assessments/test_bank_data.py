"""The real question bank (app/assessments/data/) passes the check (M11.3), and covers the
20 skills chosen for the first quizzes (see the data README). The last test loads the
bank into the test database and takes a real quiz through the API."""

import uuid

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.assessments.bank import DATA_DIR, check_bank, load_bank, read_bank
from app.db.models import AssessmentQuestion
from app.skills.taxonomy import load_taxonomy
from tests.api.test_profile import sign_up

FIRST_SKILLS = {
    "python", "sql", "docker", "git", "api-design", "cloud-computing", "linux", "rest-api",
    "aws", "unit-testing", "javascript", "backend-development", "typescript", "networking",
    "css", "postgresql", "html", "databases", "bash", "java",
}  # fmt: skip


def test_the_question_bank_has_no_problems() -> None:
    assert check_bank() == []


def test_the_first_twenty_skills_have_a_quiz() -> None:
    assert {bank.skill_id for bank in read_bank()} >= FIRST_SKILLS
    assert len(list(DATA_DIR.glob("*.json"))) >= 20


def test_answers_are_spread_over_the_options() -> None:
    """A bank where the right answer is usually in the same place can be guessed."""
    answers = [q.answer for bank in read_bank() for q in bank.questions]
    for position in range(4):
        assert answers.count(position) / len(answers) < 0.4


def test_a_real_quiz_can_be_taken_in_french(client: TestClient, db_session: Session) -> None:
    """End to end: the real bank loads, and the Python quiz runs through the API."""
    load_taxonomy(db_session)
    load_bank(db_session)
    sign_up(client, "bank@example.com")

    [quiz] = client.get("/assessments", params={"skill_id": "python"}).json()
    attempt = client.post(
        f"/assessments/{quiz['id']}/attempts", json={"content_language": "fr"}
    ).json()
    keys = {
        q["id"]: db_session.get(AssessmentQuestion, uuid.UUID(q["id"]))
        for q in attempt["questions"]
    }
    answers = [
        {"question_id": qid, "option": key.correct_option} for qid, key in keys.items() if key
    ]
    result = client.post(
        f"/assessments/attempts/{attempt['id']}/submit", json={"answers": answers}
    ).json()

    assert quiz["available"] is True
    assert all(" ?" in q["prompt"] or "?" not in q["prompt"] for q in attempt["questions"])
    assert result["result"]["score"] == 6 and result["result"]["passed"] is True
