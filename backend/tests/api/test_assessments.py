"""Tests for the assessment endpoints (M11.4, D-020). Needs the test database; no network.

A made-up skill gets a quiz with 3 questions per difficulty (the real bank comes in
M11.3). Time passing is simulated by moving an attempt's times back in the database.
- The list shows the quiz and its rules; starting draws 2 easy, 2 medium and 2 hard
  questions in the chosen language, with a server-side start time and deadline.
- A submitted attempt is graded on the server: 5 of 6 passes, 4 of 6 doesn't.
- A submission after the deadline is never a pass (`assessment_expired`), and an attempt
  left open past its deadline ends incomplete.
- The answer key never appears in any response.
- Limits: 24 hours after a result that isn't a pass, 3 attempts in 30 days.
"""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from httpx import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Assessment, AssessmentAttempt, AssessmentQuestion, User
from tests.api.test_profile import error_code, log_in, sign_up
from tests.db import factories as f

EMAIL = "taker@example.com"
DIFFICULTIES = ("easy", "medium", "hard")


@pytest.fixture
def quiz(db_session: Session) -> Assessment:
    """A quiz with 9 questions. Right answers vary (0, 1 or 2) so a fixed guess can't pass."""
    skill = f.make_skill(db_session, id="quiz-skill", name_en="Quiz skill")
    assessment = f.make_assessment(db_session, skill)
    for difficulty in DIFFICULTIES:
        for right in range(3):
            f.make_question(
                db_session,
                assessment,
                difficulty=difficulty,
                prompt_en=f"{difficulty} question {right} (en)?",
                prompt_fr=f"Question {difficulty} {right} (fr) ?",
                options_en=["one", "two", "three"],
                options_fr=["un", "deux", "trois"],
                correct_option=right,
                explanation_en=f"EXPLAIN-EN {difficulty} {right}",
                explanation_fr=f"EXPLIQUE-FR {difficulty} {right}",
            )
    return assessment


@pytest.fixture
def student(client: TestClient) -> TestClient:
    sign_up(client, EMAIL)
    return client


def the_user(session: Session) -> User:
    user = session.scalar(select(User).where(User.email == EMAIL))
    assert user is not None
    return user


def start(client: TestClient, assessment: Assessment, language: str = "en") -> Response:
    return client.post(
        f"/assessments/{assessment.id}/attempts", json={"content_language": language}
    )


def answers(session: Session, attempt: dict[str, Any], right: int) -> list[dict[str, Any]]:
    """Answers for every question: the first `right` correct, the rest wrong."""
    result = []
    for index, question in enumerate(attempt["questions"]):
        key = session.get(AssessmentQuestion, uuid.UUID(question["id"]))
        assert key is not None
        option = key.correct_option if index < right else (key.correct_option + 1) % 3
        result.append({"question_id": question["id"], "option": option})
    return result


def submit(client: TestClient, attempt: dict[str, Any], body: list[dict[str, Any]]) -> Response:
    return client.post(f"/assessments/attempts/{attempt['id']}/submit", json={"answers": body})


def take(client: TestClient, session: Session, quiz: Assessment, right: int) -> dict[str, Any]:
    started = start(client, quiz)
    assert started.status_code == 201, started.text
    submitted = submit(client, started.json(), answers(session, started.json(), right))
    assert submitted.status_code == 200, submitted.text
    return submitted.json()  # type: ignore[no-any-return]


def move_back(session: Session, attempt_id: str, delta: timedelta) -> None:
    """Pretend the attempt happened `delta` earlier."""
    attempt = session.get(AssessmentAttempt, uuid.UUID(attempt_id))
    assert attempt is not None
    attempt.started_at -= delta
    attempt.deadline_at -= delta
    if attempt.finished_at is not None:
        attempt.finished_at -= delta
    session.flush()


# --- listing -----------------------------------------------------------------


def test_the_list_shows_the_quiz_and_its_rules(student: TestClient, quiz: Assessment) -> None:
    response = student.get("/assessments", params={"skill_id": "quiz-skill"})

    assert response.status_code == 200, response.text
    [item] = response.json()
    assert item["id"] == str(quiz.id)
    assert item["format"] == "quiz"
    assert item["available"] is True
    assert item["question_count"] == 6
    assert item["time_limit_seconds"] == 540
    assert item["pass_mark"] == 5
    assert item["attempts_allowed"] == 3
    assert item["attempts_used"] == 0
    assert item["next_attempt_at"] is None
    assert item["open_attempt_id"] is None
    assert item["last_passed_at"] is None


def test_an_unknown_skill_is_not_found(student: TestClient) -> None:
    response = student.get("/assessments", params={"skill_id": "no-such-skill"})

    assert response.status_code == 404
    assert error_code(response) == "not_found"


def test_a_quiz_without_enough_questions_cannot_start(
    student: TestClient, db_session: Session
) -> None:
    skill = f.make_skill(db_session, id="thin-skill")
    thin = f.make_assessment(db_session, skill)
    f.make_question(db_session, thin, difficulty="easy")

    [item] = student.get("/assessments", params={"skill_id": "thin-skill"}).json()
    response = start(student, thin)

    assert item["available"] is False
    assert response.status_code == 409
    assert error_code(response) == "assessment_unavailable"


def test_assessments_need_a_login(client: TestClient, quiz: Assessment) -> None:
    assert client.get("/assessments", params={"skill_id": "quiz-skill"}).status_code == 401
    assert start(client, quiz).status_code == 401


# --- starting ----------------------------------------------------------------


def test_starting_draws_two_questions_per_difficulty_in_the_chosen_language(
    student: TestClient, quiz: Assessment
) -> None:
    response = start(student, quiz, "fr")

    assert response.status_code == 201, response.text
    attempt = response.json()
    assert attempt["state"] == "in_progress"
    assert attempt["content_language"] == "fr"
    questions = attempt["questions"]
    assert [q["difficulty"] for q in questions] == [
        "easy",
        "easy",
        "medium",
        "medium",
        "hard",
        "hard",
    ]
    assert [q["position"] for q in questions] == [1, 2, 3, 4, 5, 6]
    assert len({q["id"] for q in questions}) == 6
    assert all(q["prompt"].endswith("(fr) ?") for q in questions)
    assert all(q["options"] == ["un", "deux", "trois"] for q in questions)
    started = datetime.fromisoformat(attempt["started_at"])
    deadline = datetime.fromisoformat(attempt["deadline_at"])
    assert deadline - started == timedelta(seconds=540)
    assert attempt["result"] is None


def test_only_english_or_french_content(student: TestClient, quiz: Assessment) -> None:
    assert start(student, quiz, "ar").status_code == 422


def test_starting_again_gives_back_the_open_attempt(student: TestClient, quiz: Assessment) -> None:
    first = start(student, quiz)
    again = start(student, quiz, "fr")

    assert again.status_code == 200
    assert again.json()["id"] == first.json()["id"]
    assert again.json()["content_language"] == "en"
    [item] = student.get("/assessments", params={"skill_id": "quiz-skill"}).json()
    assert item["open_attempt_id"] == first.json()["id"]


# --- grading -----------------------------------------------------------------


def test_a_full_attempt_is_graded_correctly(
    student: TestClient, db_session: Session, quiz: Assessment
) -> None:
    result = take(student, db_session, quiz, right=5)

    assert result["state"] == "finished"
    assert result["result"]["score"] == 5
    assert result["result"]["max_score"] == 6
    assert result["result"]["passed"] is True
    assert result["result"]["incomplete"] is False
    assert [q["correct"] for q in result["questions"]] == [True] * 5 + [False]
    assert all(q["explanation"].startswith("EXPLAIN-EN") for q in result["questions"])
    # The same result can be read again later.
    again = student.get(f"/assessments/attempts/{result['id']}")
    assert again.status_code == 200
    assert again.json()["result"] == result["result"]


def test_four_of_six_is_not_a_pass(
    student: TestClient, db_session: Session, quiz: Assessment
) -> None:
    result = take(student, db_session, quiz, right=4)

    assert result["result"]["score"] == 4
    assert result["result"]["passed"] is False
    assert result["result"]["next_attempt_at"] is not None


def test_unanswered_questions_count_as_wrong(
    student: TestClient, db_session: Session, quiz: Assessment
) -> None:
    attempt = start(student, quiz).json()
    body = answers(db_session, attempt, right=6)[:5]

    result = submit(student, attempt, body).json()

    assert result["result"]["score"] == 5
    assert result["questions"][5]["chosen_option"] is None
    assert result["questions"][5]["correct"] is False


def test_an_attempt_is_submitted_only_once(
    student: TestClient, db_session: Session, quiz: Assessment
) -> None:
    result = take(student, db_session, quiz, right=2)

    response = submit(student, result, [])

    assert response.status_code == 409
    assert error_code(response) == "attempt_finished"


def test_answers_must_fit_the_attempt(
    student: TestClient, db_session: Session, quiz: Assessment
) -> None:
    attempt = start(student, quiz).json()
    first = attempt["questions"][0]["id"]

    unknown = submit(student, attempt, [{"question_id": str(uuid.uuid4()), "option": 0}])
    out_of_range = submit(student, attempt, [{"question_id": first, "option": 3}])

    assert unknown.status_code == 422
    assert error_code(unknown) == "invalid_answers"
    assert out_of_range.status_code == 422
    assert error_code(out_of_range) == "invalid_answers"
    # Nothing was graded: the attempt is still open.
    assert student.get(f"/assessments/attempts/{attempt['id']}").json()["state"] == "in_progress"


# --- time --------------------------------------------------------------------


def test_a_late_submission_is_not_accepted_as_a_pass(
    student: TestClient, db_session: Session, quiz: Assessment
) -> None:
    attempt = start(student, quiz).json()
    move_back(db_session, attempt["id"], timedelta(minutes=10))

    response = submit(student, attempt, answers(db_session, attempt, right=6))

    assert response.status_code == 409
    assert error_code(response) == "assessment_expired"
    result = student.get(f"/assessments/attempts/{attempt['id']}").json()["result"]
    assert result["passed"] is False
    assert result["incomplete"] is True


def test_an_attempt_left_open_past_its_time_ends_incomplete(
    student: TestClient, db_session: Session, quiz: Assessment
) -> None:
    attempt = start(student, quiz).json()
    move_back(db_session, attempt["id"], timedelta(minutes=10))

    seen = student.get(f"/assessments/attempts/{attempt['id']}").json()

    assert seen["state"] == "finished"
    assert seen["result"]["passed"] is False
    assert seen["result"]["incomplete"] is True
    assert seen["result"]["score"] == 0


# --- the answer key ----------------------------------------------------------


def test_the_answer_key_never_appears_in_any_response(
    student: TestClient, db_session: Session, quiz: Assessment
) -> None:
    listed = student.get("/assessments", params={"skill_id": "quiz-skill"})
    started = start(student, quiz)
    attempt = started.json()
    in_progress = student.get(f"/assessments/attempts/{attempt['id']}")
    submitted = submit(student, attempt, answers(db_session, attempt, right=3))
    finished = student.get(f"/assessments/attempts/{attempt['id']}")
    responses = [listed, started, in_progress, submitted, finished]

    for response in responses:
        assert "correct_option" not in response.text
    # Before grading: no explanation and no right/wrong marks.
    for response in (started, in_progress):
        assert "EXPLAIN" not in response.text
        for question in response.json()["questions"]:
            assert question["correct"] is None
            assert question["explanation"] is None
    # After grading: only whether the student's own choice was right, never which option is.
    for question in finished.json()["questions"]:
        assert set(question) == {
            "id",
            "position",
            "difficulty",
            "prompt",
            "options",
            "chosen_option",
            "correct",
            "explanation",
        }


# --- limits ------------------------------------------------------------------


def test_after_a_result_that_isnt_a_pass_the_student_waits_24_hours(
    student: TestClient, db_session: Session, quiz: Assessment
) -> None:
    result = take(student, db_session, quiz, right=1)

    too_soon = start(student, quiz)
    assert too_soon.status_code == 409
    assert error_code(too_soon) == "attempt_too_soon"
    waited_until = datetime.fromisoformat(too_soon.json()["detail"]["next_attempt_at"])
    assert waited_until == datetime.fromisoformat(result["result"]["next_attempt_at"])

    move_back(db_session, result["id"], timedelta(hours=24, minutes=1))
    assert start(student, quiz).status_code == 201


def test_three_attempts_in_30_days_at_most(
    student: TestClient, db_session: Session, quiz: Assessment
) -> None:
    user = the_user(db_session)
    now = datetime.now(UTC)
    oldest = f.make_attempt(
        db_session, user, quiz, started_at=now - timedelta(days=29), deadline_at=now
    )
    f.make_attempt(db_session, user, quiz, started_at=now - timedelta(days=2))
    f.make_attempt(db_session, user, quiz, started_at=now - timedelta(days=1))

    blocked = start(student, quiz)
    [item] = student.get("/assessments", params={"skill_id": "quiz-skill"}).json()

    assert blocked.status_code == 409
    assert error_code(blocked) == "attempt_limit_reached"
    assert item["attempts_used"] == 3
    assert item["next_attempt_at"] is not None

    oldest.started_at = now - timedelta(days=31)
    oldest.deadline_at = now - timedelta(days=31) + timedelta(minutes=9)
    oldest.finished_at = oldest.deadline_at
    db_session.flush()
    assert start(student, quiz).status_code == 201


def test_retaking_after_a_pass_is_allowed(
    student: TestClient, db_session: Session, quiz: Assessment
) -> None:
    passed = take(student, db_session, quiz, right=6)

    [item] = student.get("/assessments", params={"skill_id": "quiz-skill"}).json()

    assert item["last_passed_at"] == passed["result"]["finished_at"]
    assert start(student, quiz).status_code == 201


# --- ownership ---------------------------------------------------------------


def test_another_users_attempt_is_not_found(
    student: TestClient, db_session: Session, quiz: Assessment
) -> None:
    attempt = start(student, quiz).json()
    sign_up(student, "someone-else@example.com")
    log_in(student, "someone-else@example.com")

    seen = student.get(f"/assessments/attempts/{attempt['id']}")
    submitted = submit(student, attempt, [])

    assert seen.status_code == 404
    assert error_code(seen) == "not_found"
    assert submitted.status_code == 404


# --- results as evidence (M11.8, D-040) ----------------------------------------------


def test_a_passed_quiz_shows_the_skill_as_claimed_never_assessed(
    student: TestClient, db_session: Session, quiz: Assessment
) -> None:
    take(student, db_session, quiz, right=5)

    skills = student.get("/skills").json()

    [skill] = [s for s in skills if s["skill_id"] == "quiz-skill"]
    assert (skill["status"], skill["confidence"]) == ("claimed", "medium")
    assert skill["reason"]["code"] == "self_test_passed"
    [evidence] = skill["evidence"]
    assert (evidence["type"], evidence["quote"]) == ("self_test", "Quiz 5/6")
