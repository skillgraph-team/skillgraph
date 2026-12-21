"""Contact requests (M14.5, D-025, docs/design/sharing.md §5). Needs the test database.

Acme (a verified employer, from test_candidates.py) asks ANA (sharing her profile) to
get in touch, through her candidate code.
- Nothing about who ANA is reaches Acme before she accepts: then her name and email, and
  her GitHub only if she ticks it.
- Declining, expiring, cancelling and withdrawing all look the same to Acme: no answer.
- ANA is notified; turning sharing off cancels pending requests and hides accepted ones.
"""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.db.models import ContactRequest, Notification, Profile
from tests.api.test_candidates import ANA, EMPLOYER, org, search, user  # noqa: F401, F811
from tests.api.test_profile import error_code, log_in
from tests.db.factories import make_opportunity, make_organization

Org = dict[str, Any]
"""The `org` fixture's value (test_candidates.py)."""


def ana_code(client: TestClient, org: Org) -> str:  # noqa: F811
    log_in(client, EMPLOYER)
    found = search(client, org, skill="python").json()
    return str(next(c["code"] for c in found if c["level"] == "skills_with_evidence"))


def request(client: TestClient, org: Org, code: str):  # type: ignore[no-untyped-def]  # noqa: F811
    log_in(client, EMPLOYER)
    return client.post(
        f"/organizations/{org['id']}/candidates/{code}/contact",
        json={"message": "We'd like to talk about our backend internship."},
    )


def acme_sees(client: TestClient, org: Org) -> dict[str, Any]:  # noqa: F811
    log_in(client, EMPLOYER)
    [only] = client.get(f"/organizations/{org['id']}/contacts").json()
    return only  # type: ignore[no-any-return]


def ana_answers(client: TestClient, action: str, **body: Any) -> int:
    log_in(client, ANA)
    [pending] = client.get("/profile/contact-requests").json()
    response = client.post(f"/profile/contact-requests/{pending['id']}/{action}", json=body)
    return response.status_code


def test_nothing_leaks_before_acceptance(
    client: TestClient,
    org: Org,  # noqa: F811
    db_session: Session,
) -> None:
    profile = db_session.scalars(
        select(Profile).where(Profile.user_id == user(db_session, ANA).id)
    ).one()
    profile.display_name, profile.github_username = "Ana Example", "ana-gh"
    db_session.flush()
    code = ana_code(client, org)
    created = request(client, org, code)
    assert created.status_code == 201, created.text
    seen = acme_sees(client, org)
    assert (seen["code"], seen["status"], seen["contact"]) == (code, "pending", None)
    assert "ana" not in str(seen).lower()

    log_in(client, ANA)
    [incoming] = client.get("/profile/contact-requests").json()
    assert (incoming["organization"], incoming["status"]) == ("Acme", "pending")
    assert "backend internship" in incoming["message"]
    assert db_session.scalars(
        select(Notification.kind).where(Notification.user_id == user(db_session, ANA).id)
    ).all() == ["contact_request"]

    assert ana_answers(client, "accept", share_github=False) == 204
    contact = acme_sees(client, org)["contact"]
    assert contact == {"name": "Ana Example", "email": ANA, "github": None}


def test_github_only_if_ticked(client: TestClient, org: Org, db_session: Session) -> None:  # noqa: F811
    profile = db_session.scalars(
        select(Profile).where(Profile.user_id == user(db_session, ANA).id)
    ).one()
    profile.github_username = "ana-gh"
    db_session.flush()
    request(client, org, ana_code(client, org))
    ana_answers(client, "accept", share_github=True)
    assert acme_sees(client, org)["contact"]["github"] == "https://github.com/ana-gh"


def test_declining_looks_like_no_answer(client: TestClient, org: Org) -> None:  # noqa: F811
    request(client, org, ana_code(client, org))
    assert ana_answers(client, "decline") == 204
    seen = acme_sees(client, org)
    assert (seen["status"], seen["contact"]) == ("no_answer", None)


def test_expired_requests_look_the_same(
    client: TestClient,
    org: Org,  # noqa: F811
    db_session: Session,
) -> None:
    request(client, org, ana_code(client, org))
    db_session.execute(
        update(ContactRequest).values(expires_at=datetime.now(UTC) - timedelta(days=1))
    )
    seen = acme_sees(client, org)
    assert (seen["status"], seen["contact"]) == ("no_answer", None)
    log_in(client, ANA)
    [old] = client.get("/profile/contact-requests").json()
    assert old["status"] == "expired"
    response = client.post(f"/profile/contact-requests/{old['id']}/accept", json={})
    assert response.status_code == 409 and error_code(response) == "not_pending"


def test_withdrawing_and_sharing_off_hide_the_details(
    client: TestClient,
    org: Org,  # noqa: F811
) -> None:
    code = ana_code(client, org)
    request(client, org, code)
    ana_answers(client, "accept")
    log_in(client, ANA)
    [accepted] = client.get("/profile/contact-requests").json()
    client.post(f"/profile/contact-requests/{accepted['id']}/withdraw", json={})
    assert acme_sees(client, org)["contact"] is None

    # a new request, then ANA stops sharing: it's cancelled at once
    assert request(client, org, code).status_code == 201
    log_in(client, ANA)
    client.put("/profile/sharing", json={"level": "hidden"})
    log_in(client, EMPLOYER)
    statuses = {c["status"] for c in client.get(f"/organizations/{org['id']}/contacts").json()}
    assert statuses == {"no_answer"}


def test_one_pending_request_at_a_time(client: TestClient, org: Org) -> None:  # noqa: F811
    code = ana_code(client, org)
    assert request(client, org, code).status_code == 201
    again = request(client, org, code)
    assert again.status_code == 409 and error_code(again) == "already_requested"


def test_a_request_names_only_the_organizations_own_visible_posting(
    client: TestClient,
    org: Org,  # noqa: F811
    db_session: Session,
) -> None:
    """Audit fix: an unknown posting used to fail with a 500, and another organization's
    (or a pending one) was accepted and its title shown to the student."""
    other = make_opportunity(db_session, organization_id=make_organization(db_session).id)
    pending = make_opportunity(db_session, organization_id=org["id"], status="pending")
    own = make_opportunity(db_session, organization_id=org["id"], status="approved")
    code = ana_code(client, org)

    def ask(opportunity_id: object):  # type: ignore[no-untyped-def]
        return client.post(
            f"/organizations/{org['id']}/candidates/{code}/contact",
            json={"message": "Hello", "opportunity_id": str(opportunity_id)},
        )

    for wrong in (uuid.uuid4(), other.id, pending.id):
        response = ask(wrong)
        assert response.status_code == 404 and error_code(response) == "posting_not_found"
    assert ask(own.id).status_code == 201
