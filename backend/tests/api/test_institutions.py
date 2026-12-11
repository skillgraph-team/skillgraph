"""Institution cohorts and student linking (M15.2, D-026, docs/design/institutions.md).
Needs the test database.

- Members of a verified university or training center create cohorts, each with an
  invite code; employers and unverified institutions can't; outsiders see nothing.
- A student links with a code and explicit consent; closed and unknown codes are refused.
- The linked count is shown only from 10 students (minimum group size).
- `linked_students` is the gate every figure reads: unlinking or deleting the account
  removes the student at once.
"""

from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import AuditEntry, Organization, User
from app.services.institutions import linked_students
from tests.api.test_profile import PASSWORD, error_code, log_in, sign_up

STAFF, STUDENT, OTHER = "staff@uni.example", "student@example.com", "other@example.com"


def verify(session: Session, org_id: str) -> None:
    org = session.get_one(Organization, org_id)
    org.verified_at = org.created_at
    session.flush()


@pytest.fixture
def uni(client: TestClient, db_session: Session) -> dict[str, Any]:
    """A verified university run by STAFF, with one cohort. Logged in as STAFF."""
    for email in (STUDENT, OTHER):
        sign_up(client, email)
    sign_up(client, STAFF)
    body: dict[str, Any] = client.post(
        "/organizations", json={"name": "Université d'Alger", "kind": "university"}
    ).json()
    verify(db_session, body["id"])
    cohort = client.post(
        f"/organizations/{body['id']}/cohorts", json={"name": "M2 Informatique 2026"}
    )
    assert cohort.status_code == 201, cohort.text
    body["cohort"] = cohort.json()
    return body


def link(client: TestClient, email: str, code: str, **extra: Any):  # type: ignore[no-untyped-def]
    log_in(client, email)
    return client.post("/profile/institutions", json={"code": code} | extra)


def students(session: Session, uni: dict[str, Any], cohort: bool = False) -> set:  # type: ignore[type-arg]
    query = linked_students(uni["id"], uni["cohort"]["id"] if cohort else None)
    return set(session.scalars(query))


def user_id(session: Session, email: str):  # type: ignore[no-untyped-def]
    return session.scalars(select(User.id).where(User.email == email)).one()


def test_a_cohort_has_a_readable_invite_code(uni: dict[str, Any], db_session: Session) -> None:
    cohort = uni["cohort"]
    assert cohort["name"] == "M2 Informatique 2026" and not cohort["closed"]
    assert len(cohort["code"]) == 8 and not set(cohort["code"]) & set("O0I1")
    assert cohort["linked"] is None  # fewer than 10
    actions = db_session.scalars(select(AuditEntry.action)).all()
    assert "cohort_created" in actions


def test_only_verified_institutions_create_cohorts(
    client: TestClient, uni: dict[str, Any], db_session: Session
) -> None:
    employer = client.post("/organizations", json={"name": "Acme", "kind": "employer"}).json()
    verify(db_session, employer["id"])
    refused = client.post(f"/organizations/{employer['id']}/cohorts", json={"name": "X"})
    assert refused.status_code == 403 and error_code(refused) == "not_allowed"
    school = client.post("/organizations", json={"name": "Centre", "kind": "training_center"})
    refused = client.post(f"/organizations/{school.json()['id']}/cohorts", json={"name": "X"})
    assert refused.status_code == 403  # not verified yet
    log_in(client, OTHER)
    assert client.get(f"/organizations/{uni['id']}/cohorts").status_code == 404


def test_linking_needs_consent(
    client: TestClient, uni: dict[str, Any], db_session: Session
) -> None:
    code = uni["cohort"]["code"]
    refused = link(client, STUDENT, code)
    assert refused.status_code == 422 and error_code(refused) == "institution_consent_required"
    assert link(client, STUDENT, code, consent=False).status_code == 422
    assert students(db_session, uni) == set()

    linked = link(client, STUDENT, code.lower(), consent=True)  # codes ignore case
    assert linked.status_code == 201, linked.text
    body = linked.json()
    assert body["institution"] == "Université d'Alger" and body["cohort"] == "M2 Informatique 2026"
    assert body["consented_at"]
    assert students(db_session, uni) == {user_id(db_session, STUDENT)}
    assert students(db_session, uni, cohort=True) == {user_id(db_session, STUDENT)}
    again = link(client, STUDENT, code, consent=True)
    assert again.status_code == 409 and error_code(again) == "already_linked"


def test_unknown_and_closed_codes_are_refused(
    client: TestClient, uni: dict[str, Any], db_session: Session
) -> None:
    unknown = link(client, STUDENT, "ZZZZZZZZ", consent=True)
    assert unknown.status_code == 404 and error_code(unknown) == "code_not_found"
    log_in(client, STAFF)
    closed = client.post(f"/organizations/{uni['id']}/cohorts/{uni['cohort']['id']}/close")
    assert closed.status_code == 200 and closed.json()["closed"]
    refused = link(client, STUDENT, uni["cohort"]["code"], consent=True)
    assert refused.status_code == 404 and error_code(refused) == "code_not_found"


def test_unlinking_removes_the_student_at_once(
    client: TestClient, uni: dict[str, Any], db_session: Session
) -> None:
    link_id = link(client, STUDENT, uni["cohort"]["code"], consent=True).json()["id"]
    [mine] = client.get("/profile/institutions").json()
    assert mine["id"] == link_id
    assert client.delete(f"/profile/institutions/{link_id}").status_code == 204
    assert client.get("/profile/institutions").json() == []
    assert students(db_session, uni) == set()
    log_in(client, OTHER)
    assert client.delete(f"/profile/institutions/{link_id}").status_code == 404


def test_deleting_the_account_removes_the_student(
    client: TestClient, uni: dict[str, Any], db_session: Session
) -> None:
    link(client, STUDENT, uni["cohort"]["code"], consent=True)
    assert client.post("/account/delete", json={"password": PASSWORD}).status_code == 204
    assert students(db_session, uni) == set()


def test_the_linked_count_shows_only_from_ten_students(
    client: TestClient, uni: dict[str, Any]
) -> None:
    code = uni["cohort"]["code"]
    for n in range(10):
        sign_up(client, f"s{n}@example.com")
        assert link(client, f"s{n}@example.com", code, consent=True).status_code == 201
    log_in(client, STAFF)
    [cohort] = client.get(f"/organizations/{uni['id']}/cohorts").json()
    assert cohort["linked"] == 10
