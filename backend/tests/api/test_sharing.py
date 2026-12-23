"""Student visibility settings (M14.2, D-025, docs/design/sharing.md). Needs the test database.

- Sharing is off (`hidden`) by default, also for a student who never opened their profile.
- A level above hidden needs the student's consent (`consent: true`), recorded with its
  time; turning it off withdraws it.
- `shared_students` is the one gate every recruiter feature reads: a hidden student never
  appears in it, turning sharing off removes them at once, and so does deleting the account.
- A consent older than the present text (`SHARING_TEXT_DATE`, M18.11) keeps its level and its
  date; the student is told (`text_changed`) until they agree again or turn sharing off.
"""

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Profile, User
from app.services import sharing
from app.services.sharing import (
    SHARING_TEXT_DATE,
    agreed_to_present_text,
    shared_students,
    sharing_level_of,
)
from tests.api.test_profile import PASSWORD, error_code, log_in, sign_up

STUDENT, OTHER = "student@example.com", "other@example.com"


def user_id(session: Session, email: str):  # type: ignore[no-untyped-def]
    return session.scalars(select(User.id).where(User.email == email)).one()


def shared(session: Session, minimum: str = "skills") -> set:  # type: ignore[type-arg]
    return set(session.scalars(shared_students(minimum)))  # type: ignore[arg-type]


def test_sharing_is_off_by_default(client: TestClient, db_session: Session) -> None:
    sign_up(client, STUDENT)
    body = client.get("/profile/sharing").json()
    assert body == {"level": "hidden", "consented_at": None, "text_changed": False}
    assert shared(db_session) == set()
    assert sharing_level_of(db_session, user_id(db_session, STUDENT)) == "hidden"


def test_sharing_needs_consent(client: TestClient) -> None:
    sign_up(client, STUDENT)
    refused = client.put("/profile/sharing", json={"level": "skills"})
    assert refused.status_code == 422 and error_code(refused) == "sharing_consent_required"
    refused = client.put("/profile/sharing", json={"level": "skills", "consent": False})
    assert refused.status_code == 422
    assert (
        client.put("/profile/sharing", json={"level": "nonsense", "consent": True}).status_code
        == 422
    )
    assert client.get("/profile/sharing").json()["level"] == "hidden"


def test_a_shared_student_appears_at_their_level_only(
    client: TestClient, db_session: Session
) -> None:
    sign_up(client, OTHER)
    sign_up(client, STUDENT)
    response = client.put("/profile/sharing", json={"level": "skills", "consent": True})
    assert response.status_code == 200, response.text
    assert response.json()["level"] == "skills" and response.json()["consented_at"]
    student = user_id(db_session, STUDENT)
    assert shared(db_session) == {student}
    assert shared(db_session, "skills_with_evidence") == set()

    client.put("/profile/sharing", json={"level": "skills_with_evidence", "consent": True})
    assert shared(db_session, "skills_with_evidence") == {student}
    assert sharing_level_of(db_session, student) == "skills_with_evidence"


def test_turning_it_off_hides_the_student_at_once(client: TestClient, db_session: Session) -> None:
    sign_up(client, STUDENT)
    client.put("/profile/sharing", json={"level": "skills_with_evidence", "consent": True})
    response = client.put("/profile/sharing", json={"level": "hidden"})
    assert response.status_code == 200
    assert response.json() == {"level": "hidden", "consented_at": None, "text_changed": False}
    assert shared(db_session) == set()


def test_deleting_the_account_hides_the_student(client: TestClient, db_session: Session) -> None:
    sign_up(client, STUDENT)
    client.put("/profile/sharing", json={"level": "skills", "consent": True})
    response = client.post("/account/delete", json={"password": PASSWORD})
    assert response.status_code == 204, response.text
    assert shared(db_session) == set()


def test_each_student_sets_only_their_own(client: TestClient, db_session: Session) -> None:
    sign_up(client, STUDENT)
    client.put("/profile/sharing", json={"level": "skills", "consent": True})
    sign_up(client, OTHER)
    assert client.get("/profile/sharing").json()["level"] == "hidden"
    client.put("/profile/sharing", json={"level": "hidden"})
    log_in(client, STUDENT)
    assert client.get("/profile/sharing").json()["level"] == "skills"
    assert shared(db_session) == {user_id(db_session, STUDENT)}


def consent_given_at(session: Session, at: datetime) -> None:
    session.scalars(select(Profile)).one().sharing_consent_at = at
    session.flush()


def test_a_changed_text_is_announced_and_changes_nothing_else(
    client: TestClient, db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    sign_up(client, STUDENT)
    client.put("/profile/sharing", json={"level": "skills", "consent": True})
    student = user_id(db_session, STUDENT)
    consent_given_at(db_session, SHARING_TEXT_DATE)
    assert client.get("/profile/sharing").json()["text_changed"] is False
    assert agreed_to_present_text(db_session, student) is True

    old = SHARING_TEXT_DATE - timedelta(seconds=1)
    consent_given_at(db_session, old)
    body = client.get("/profile/sharing").json()
    assert (body["level"], body["text_changed"]) == ("skills", True)
    assert datetime.fromisoformat(body["consented_at"]) == old
    assert shared(db_session) == {student}, "still shared, at the same level"
    assert agreed_to_present_text(db_session, student) is False

    # Agreeing again, at a time when the text is out (whatever the date of this test run).
    monkeypatch.setattr(sharing, "SHARING_TEXT_DATE", datetime(2026, 1, 1, tzinfo=UTC))
    again = client.put("/profile/sharing", json={"level": "skills", "consent": True}).json()
    assert (again["level"], again["text_changed"]) == ("skills", False)
    assert agreed_to_present_text(db_session, student) is True


def test_who_doesnt_share_has_agreed_to_nothing(client: TestClient, db_session: Session) -> None:
    sign_up(client, STUDENT)
    student = user_id(db_session, STUDENT)
    assert agreed_to_present_text(db_session, student) is False
    client.put("/profile/sharing", json={"level": "hidden"})
    assert agreed_to_present_text(db_session, student) is False
    assert client.get("/profile/sharing").json()["text_changed"] is False
