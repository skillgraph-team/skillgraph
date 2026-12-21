"""Employer postings and their moderation through the API (M13.3). Needs the test database.

- Members of a verified employer submit, edit and withdraw postings; an unverified
  organization or one that isn't an employer can't submit; outsiders see nothing (404).
- New and edited postings are `pending`: students never see them.
- Only platform admins approve or reject (with a reason code), never for their own
  organization; only pending postings can be decided.
- Approval reads the requirements with the rules, so the posting is matched at once.
- Withdrawing hides a posting from students, search and matching; a saved match stays,
  labeled closed (M13.5).
- Every step is in the audit log.
"""

from datetime import date, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import AuditEntry, Organization, User
from app.skills.taxonomy import load_taxonomy
from tests.api.test_profile import error_code, log_in, sign_up

EMPLOYER, OUTSIDER, STAFF, STUDENT = (
    "employer@example.com",
    "outsider@example.com",
    "staff@example.com",
    "student@example.com",
)
POSTING = {
    "title": "Backend intern",
    "kind": "internship",
    "description": "We are looking for an intern who knows Python and PostgreSQL.",
    "language": "en",
    "location": "Algiers",
}


def as_user(client: TestClient, email: str) -> TestClient:
    log_in(client, email)
    return client


@pytest.fixture
def org(client: TestClient, db_session: Session) -> dict[str, Any]:
    """A verified employer whose admin is EMPLOYER; OUTSIDER, STUDENT and STAFF (platform
    admin) exist. The client ends logged in as EMPLOYER."""
    load_taxonomy(db_session)
    for email in (OUTSIDER, STAFF, STUDENT):
        sign_up(client, email)
    staff = db_session.scalars(select(User).where(User.email == STAFF)).one()
    staff.is_platform_admin = True
    sign_up(client, EMPLOYER)
    created = client.post("/organizations", json={"name": "Acme", "kind": "employer"})
    assert created.status_code == 201, created.text
    body: dict[str, Any] = created.json()
    organization = db_session.get(Organization, body["id"])
    assert organization is not None
    organization.verified_at = organization.created_at
    db_session.flush()
    return body


def submit(client: TestClient, org: dict[str, Any], **changes: Any) -> dict[str, Any]:
    response = client.post(f"/organizations/{org['id']}/postings", json=POSTING | changes)
    assert response.status_code == 201, response.text
    body: dict[str, Any] = response.json()
    return body


def approve(client: TestClient, posting: dict[str, Any]) -> dict[str, Any]:
    as_user(client, STAFF)
    response = client.post(f"/admin/postings/{posting['id']}/approve")
    assert response.status_code == 200, response.text
    body: dict[str, Any] = response.json()
    return body


def student_titles(client: TestClient) -> list[str]:
    as_user(client, STUDENT)
    return [p["title"] for p in client.get("/opportunities").json()]


def actions(session: Session) -> list[str]:
    return list(session.scalars(select(AuditEntry.action).order_by(AuditEntry.created_at)))


def test_a_submitted_posting_is_pending_and_hidden_from_students(
    client: TestClient, org: dict[str, Any]
) -> None:
    posting = submit(client, org)
    assert (posting["status"], posting["organization"]) == ("pending", "Acme")
    [listed] = client.get(f"/organizations/{org['id']}/postings").json()
    assert listed["id"] == posting["id"]
    assert student_titles(client) == []
    assert client.get(f"/opportunities/{posting['id']}").status_code == 404
    assert client.get("/opportunities/search").json()["total"] == 0


def test_only_a_verified_employer_can_submit(
    client: TestClient, org: dict[str, Any], db_session: Session
) -> None:
    organization = db_session.get(Organization, org["id"])
    assert organization is not None
    organization.verified_at = None
    db_session.flush()
    response = client.post(f"/organizations/{org['id']}/postings", json=POSTING)
    assert response.status_code == 403 and error_code(response) == "not_allowed"

    university = client.post("/organizations", json={"name": "Uni", "kind": "university"}).json()
    db_session.get(Organization, university["id"]).verified_at = organization.created_at  # type: ignore[union-attr]
    db_session.flush()
    response = client.post(f"/organizations/{university['id']}/postings", json=POSTING)
    assert response.status_code == 403 and error_code(response) == "not_allowed"


def test_an_outsider_sees_and_submits_nothing(client: TestClient, org: dict[str, Any]) -> None:
    posting = submit(client, org)
    as_user(client, OUTSIDER)
    assert client.get(f"/organizations/{org['id']}/postings").status_code == 404
    assert client.post(f"/organizations/{org['id']}/postings", json=POSTING).status_code == 404
    response = client.post(f"/organizations/{org['id']}/postings/{posting['id']}/withdraw")
    assert response.status_code == 404


def test_only_platform_admins_approve(client: TestClient, org: dict[str, Any]) -> None:
    posting = submit(client, org)
    for email in (EMPLOYER, STUDENT):
        as_user(client, email)
        response = client.post(f"/admin/postings/{posting['id']}/approve")
        assert response.status_code == 403 and error_code(response) == "not_allowed"
        assert client.get("/admin/postings").status_code == 403
    as_user(client, STAFF)
    [waiting] = client.get("/admin/postings", params={"status": "pending"}).json()
    assert waiting["id"] == posting["id"]
    assert waiting["quality_flags"] == ["short_description"]  # M13.5: under 200 characters
    assert approve(client, posting)["status"] == "approved"


def test_a_platform_admin_cant_moderate_their_own_organization(
    client: TestClient, org: dict[str, Any]
) -> None:
    client.post(f"/organizations/{org['id']}/members", json={"email": STAFF})
    posting = submit(client, org)
    as_user(client, STAFF)
    response = client.post(f"/admin/postings/{posting['id']}/approve")
    assert response.status_code == 403 and error_code(response) == "not_allowed"


def test_approval_reads_the_requirements_and_makes_it_matchable(
    client: TestClient, org: dict[str, Any]
) -> None:
    posting = submit(client, org)
    approve(client, posting)
    assert student_titles(client) == ["Backend intern"]
    detail = client.get(f"/opportunities/{posting['id']}").json()
    assert {r["skill_id"] for r in detail["requirements"]} >= {"python", "postgresql"}
    matched = client.post("/matches")
    assert matched.status_code == 200, matched.text
    assert [m["opportunity"]["id"] for m in matched.json()] == [posting["id"]]


def test_rejection_needs_a_reason_code_and_keeps_it_hidden(
    client: TestClient, org: dict[str, Any]
) -> None:
    posting = submit(client, org)
    as_user(client, STAFF)
    url = f"/admin/postings/{posting['id']}/reject"
    assert client.post(url, json={"reason": "because"}).status_code == 422
    response = client.post(url, json={"reason": "suspected_scam"})
    assert response.status_code == 200, response.text
    assert (response.json()["status"], response.json()["rejection_reason"]) == (
        "rejected",
        "suspected_scam",
    )
    assert student_titles(client) == []


def test_only_pending_postings_can_be_decided(client: TestClient, org: dict[str, Any]) -> None:
    posting = submit(client, org)
    approve(client, posting)
    response = client.post(f"/admin/postings/{posting['id']}/reject", json={"reason": "spam"})
    assert response.status_code == 409 and error_code(response) == "not_pending"


def test_editing_sends_it_back_to_review(client: TestClient, org: dict[str, Any]) -> None:
    posting = submit(client, org)
    approve(client, posting)
    as_user(client, EMPLOYER)
    response = client.patch(
        f"/organizations/{org['id']}/postings/{posting['id']}", json={"title": "Data intern"}
    )
    assert response.status_code == 200, response.text
    assert (response.json()["status"], response.json()["title"]) == ("pending", "Data intern")
    assert student_titles(client) == []


def test_withdrawing_hides_it_everywhere_and_is_final(
    client: TestClient, org: dict[str, Any]
) -> None:
    posting = submit(client, org)
    approve(client, posting)
    as_user(client, STUDENT)
    assert len(client.post("/matches").json()) == 1

    as_user(client, EMPLOYER)
    url = f"/organizations/{org['id']}/postings/{posting['id']}"
    response = client.post(f"{url}/withdraw")
    assert response.status_code == 200 and response.json()["status"] == "withdrawn"
    edited = client.patch(url, json={"title": "Again"})
    assert edited.status_code == 409 and error_code(edited) == "posting_withdrawn"

    assert student_titles(client) == []
    assert client.get(f"/opportunities/{posting['id']}").status_code == 404
    assert client.get("/opportunities/search").json()["total"] == 0
    # M13.5: a student's match stays, labeled closed and without the link to apply.
    [match] = client.get("/matches").json()
    assert match["posting_closed"] is True and match["opportunity"]["url"] is None


def test_a_closed_posting_shows_as_expired_and_is_hidden(
    client: TestClient, org: dict[str, Any]
) -> None:
    yesterday = (date.today() - timedelta(days=1)).isoformat()
    posting = submit(client, org, closes_on=yesterday)
    approve(client, posting)
    as_user(client, EMPLOYER)
    [listed] = client.get(f"/organizations/{org['id']}/postings").json()
    assert listed["status"] == "expired"
    assert student_titles(client) == []


def test_every_step_is_audited(
    client: TestClient, org: dict[str, Any], db_session: Session
) -> None:
    first, second = submit(client, org), submit(client, org, title="Second")
    approve(client, first)
    client.post(f"/admin/postings/{second['id']}/reject", json={"reason": "duplicate"})
    as_user(client, EMPLOYER)
    client.patch(f"/organizations/{org['id']}/postings/{first['id']}", json={"title": "New"})
    client.post(f"/organizations/{org['id']}/postings/{first['id']}/withdraw")
    assert actions(db_session)[-6:] == [
        "posting_submitted",
        "posting_submitted",
        "posting_approved",
        "posting_rejected",
        "posting_edited",
        "posting_withdrawn",
    ]


def test_editing_a_rejected_posting_counts_against_the_plan(
    client: TestClient, org: dict[str, Any]
) -> None:
    """Audit fix: a rejected posting doesn't count as active, and editing it made it
    pending (active) again without checking the plan's limit (free: 2)."""
    rejected = submit(client, org)
    as_user(client, STAFF)
    client.post(f"/admin/postings/{rejected['id']}/reject", json={"reason": "spam"})
    as_user(client, EMPLOYER)
    submit(client, org)
    submit(client, org)  # the free plan's 2 active postings
    response = client.patch(
        f"/organizations/{org['id']}/postings/{rejected['id']}", json={"title": "Data intern"}
    )
    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "plan_limit_reached"
