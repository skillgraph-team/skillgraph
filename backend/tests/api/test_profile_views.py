"""Who viewed my profile (M14.7, docs/design/sharing.md §4). Needs the test database.

Acme (a verified employer, from test_candidates.py) lists ANA in a search and opens her
card. ANA sees Acme, how often, and when; never which member. Entries older than 12
months aren't shown; another student's views never are.
"""

from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.db.models import AuditEntry
from tests.api.test_candidates import ANA, BOB, EMPLOYER, org, search, user  # noqa: F401, F811
from tests.api.test_contact_requests import ana_code
from tests.api.test_profile import log_in

Org = dict[str, Any]


def views(client: TestClient, email: str) -> list[dict[str, Any]]:
    log_in(client, email)
    response = client.get("/profile/sharing/views")
    assert response.status_code == 200
    return response.json()  # type: ignore[no-any-return]


def test_nobody_viewed_yet(client: TestClient, org: Org) -> None:  # noqa: F811
    assert views(client, ANA) == []


def test_lists_the_organization_with_counts_not_the_member(
    client: TestClient,
    org: Org,  # noqa: F811
) -> None:
    code = ana_code(client, org)  # one search: Acme lists ANA once
    assert client.get(f"/organizations/{org['id']}/candidates/{code}").status_code == 200

    [acme] = views(client, ANA)
    assert set(acme) == {"organization", "listed", "viewed", "last_at"}
    assert acme["organization"] == "Acme"
    assert (acme["listed"], acme["viewed"]) == (1, 1)
    assert datetime.fromisoformat(acme["last_at"]) > datetime.now(UTC) - timedelta(minutes=5)


def test_only_my_own_views_from_the_last_12_months(
    client: TestClient,
    org: Org,  # noqa: F811
    db_session: Session,
) -> None:
    ana_code(client, org)  # lists ANA and BOB
    assert len(views(client, BOB)) == 1
    db_session.execute(
        update(AuditEntry)
        .where(AuditEntry.target_user_id == user(db_session, ANA).id)
        .values(created_at=datetime.now(UTC) - timedelta(days=366))
    )
    db_session.flush()
    assert views(client, ANA) == []


def test_needs_a_login(client: TestClient) -> None:
    assert client.get("/profile/sharing/views").status_code == 401
