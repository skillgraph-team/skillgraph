"""Roles and organizations through the API (M13.2, D-023). Needs the test database.

Each role does exactly what D-023 allows and nothing more:
- any signed-in user creates an organization (its admin; unverified);
- an outsider can't see it (404, existence not revealed);
- a member sees it and its members, and can leave, but can't rename or manage members;
- an admin renames and manages members; one admin always remains (`last_admin`);
- a platform admin lists and verifies organizations (never their own) and reads the
  audit log; nobody else can (403).
Audit entries are written for every sensitive action, and survive account deletion.
"""

from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import AuditEntry, User
from tests.api.test_profile import error_code, log_in, sign_up

ADMIN, MEMBER, OUTSIDER, STAFF = (
    "admin@example.com",
    "member@example.com",
    "outsider@example.com",
    "staff@example.com",
)


@pytest.fixture
def org(client: TestClient, db_session: Session) -> dict[str, Any]:
    """An employer created by ADMIN, with MEMBER added; OUTSIDER and STAFF exist too.
    STAFF is a platform admin. The client ends logged in as ADMIN."""
    for email in (MEMBER, OUTSIDER, STAFF):
        sign_up(client, email)
    staff = db_session.scalars(select(User).where(User.email == STAFF)).one()
    staff.is_platform_admin = True
    db_session.flush()
    sign_up(client, ADMIN)
    created = client.post("/organizations", json={"name": "Acme", "kind": "employer"})
    assert created.status_code == 201, created.text
    body: dict[str, Any] = created.json()
    added = client.post(
        f"/organizations/{body['id']}/members", json={"email": "MEMBER@example.com"}
    )
    assert added.status_code == 201, added.text
    body["member_id"] = added.json()["user_id"]
    body["admin_id"] = str(db_session.scalars(select(User.id).where(User.email == ADMIN)).one())
    return body


def as_user(client: TestClient, email: str) -> TestClient:
    log_in(client, email)
    return client


def actions(session: Session) -> list[str]:
    return list(session.scalars(select(AuditEntry.action).order_by(AuditEntry.created_at)))


def test_creating_makes_the_caller_admin_of_an_unverified_organization(
    client: TestClient, org: dict[str, Any], db_session: Session
) -> None:
    assert (org["my_role"], org["verified"], org["kind"]) == ("admin", False, "employer")
    [mine] = client.get("/organizations").json()
    assert mine["id"] == org["id"]
    assert actions(db_session)[:2] == ["organization_created", "member_added"]


def test_an_outsider_cant_see_it(client: TestClient, org: dict[str, Any]) -> None:
    as_user(client, OUTSIDER)
    response = client.get(f"/organizations/{org['id']}")
    assert response.status_code == 404 and error_code(response) == "not_found"
    assert client.get("/organizations").json() == []


def test_a_member_sees_it_but_cant_manage_it(client: TestClient, org: dict[str, Any]) -> None:
    as_user(client, MEMBER)
    seen = client.get(f"/organizations/{org['id']}").json()
    assert seen["my_role"] == "member"
    assert {(m["email"], m["role"]) for m in seen["members"]} == {
        (ADMIN, "admin"),
        (MEMBER, "member"),
    }
    for response in (
        client.patch(f"/organizations/{org['id']}", json={"name": "Mine now"}),
        client.post(f"/organizations/{org['id']}/members", json={"email": OUTSIDER}),
        client.patch(
            f"/organizations/{org['id']}/members/{org['admin_id']}", json={"role": "member"}
        ),
        client.delete(f"/organizations/{org['id']}/members/{org['admin_id']}"),
    ):
        assert response.status_code == 403 and error_code(response) == "not_allowed"


def test_a_member_can_leave(client: TestClient, org: dict[str, Any]) -> None:
    as_user(client, MEMBER)
    assert (
        client.delete(f"/organizations/{org['id']}/members/{org['member_id']}").status_code == 204
    )
    assert client.get("/organizations").json() == []


def test_an_admin_renames_and_manages_members(
    client: TestClient, org: dict[str, Any], db_session: Session
) -> None:
    base = f"/organizations/{org['id']}"
    assert client.patch(base, json={"name": "Acme Ltd"}).json()["name"] == "Acme Ltd"
    unknown = client.post(f"{base}/members", json={"email": "nobody@example.com"})
    assert unknown.status_code == 404 and error_code(unknown) == "user_not_found"
    twice = client.post(f"{base}/members", json={"email": MEMBER})
    assert twice.status_code == 409 and error_code(twice) == "already_member"

    promoted = client.patch(f"{base}/members/{org['member_id']}", json={"role": "admin"})
    assert promoted.json()["role"] == "admin"
    assert client.delete(f"{base}/members/{org['member_id']}").status_code == 204
    assert actions(db_session)[-3:] == [
        "organization_renamed",
        "member_role_changed",
        "member_removed",
    ]


def test_an_organization_always_keeps_one_admin(client: TestClient, org: dict[str, Any]) -> None:
    base = f"/organizations/{org['id']}"
    demote = client.patch(f"{base}/members/{org['admin_id']}", json={"role": "member"})
    leave = client.delete(f"{base}/members/{org['admin_id']}")
    for response in (demote, leave):
        assert response.status_code == 409 and error_code(response) == "last_admin"

    client.patch(f"{base}/members/{org['member_id']}", json={"role": "admin"})
    assert client.delete(f"{base}/members/{org['admin_id']}").status_code == 204


def test_only_a_platform_admin_verifies_and_reads_the_audit_log(
    client: TestClient, org: dict[str, Any]
) -> None:
    verify = f"/admin/organizations/{org['id']}/verify"
    for email in (ADMIN, MEMBER, OUTSIDER):
        as_user(client, email)
        for response in (
            client.post(verify),
            client.get("/admin/organizations"),
            client.get("/admin/audit"),
        ):
            assert response.status_code == 403 and error_code(response) == "not_allowed"

    as_user(client, STAFF)
    [pending] = client.get("/admin/organizations", params={"unverified": True}).json()
    assert pending["id"] == org["id"]
    assert client.post(verify).json()["verified"] is True
    assert client.get("/admin/organizations", params={"unverified": True}).json() == []
    log = client.get("/admin/audit", params={"organization_id": org["id"]}).json()
    assert log[0]["action"] == "organization_verified"
    assert client.post(f"/admin/organizations/{org['id']}/unverify").json()["verified"] is False


def test_a_platform_admin_sees_any_organization_but_doesnt_manage_its_members(
    client: TestClient, org: dict[str, Any]
) -> None:
    as_user(client, STAFF)
    seen = client.get(f"/organizations/{org['id']}")
    assert seen.status_code == 200 and seen.json()["my_role"] is None
    assert client.patch(f"/organizations/{org['id']}", json={"name": "x"}).status_code == 403


def test_nobody_verifies_their_own_organization(client: TestClient, org: dict[str, Any]) -> None:
    as_user(client, STAFF)
    own = client.post("/organizations", json={"name": "Staff Co", "kind": "training_center"}).json()
    response = client.post(f"/admin/organizations/{own['id']}/verify")
    assert response.status_code == 403 and error_code(response) == "not_allowed"


def test_audit_entries_survive_deleting_the_account(
    client: TestClient, org: dict[str, Any], db_session: Session
) -> None:
    from tests.api.test_profile import PASSWORD

    as_user(client, MEMBER)
    assert client.post("/account/delete", json={"password": PASSWORD}).status_code == 204
    db_session.expire_all()
    added = db_session.scalars(select(AuditEntry).where(AuditEntry.action == "member_added")).one()
    assert added.target_user_id is None and added.actor_id is not None
