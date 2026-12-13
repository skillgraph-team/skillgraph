"""Upgrading with an activation code (M16.3, D-028). Needs the test database; every account
and code is made up. The end-to-end case: a limit is reached, a code is redeemed, and the
very next request passes.
"""

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db.models import User
from app.main import app
from app.services import plans
from app.services.activation_codes import create_codes, redeem_for_user
from tests.api.test_employer_postings import EMPLOYER, POSTING, STAFF, STUDENT, org, submit
from tests.api.test_profile import log_in
from tests.db import factories as f

__all__ = ["org"]  # the fixture, imported for its use below

CV = Path(__file__).resolve().parents[1] / "fixtures" / "cv" / "cv_en.pdf"


@pytest.fixture
def uploads(tmp_path: Path) -> Iterator[None]:
    settings = get_settings().model_copy(update={"upload_dir": tmp_path})
    app.dependency_overrides[get_settings] = lambda: settings
    yield
    app.dependency_overrides.pop(get_settings, None)


def user_named(session: Session, email: str) -> User:
    return session.scalars(select(User).where(User.email == email)).one()


def make_codes(client: TestClient, **body: Any) -> list[str]:
    """Codes made by STAFF (a platform admin); the client ends logged in as STAFF."""
    log_in(client, STAFF)
    response = client.post(
        "/admin/activation-codes", json={"audience": "student", "days": 30, "max_uses": 1} | body
    )
    assert response.status_code == 201, response.text
    return [c["code"] for c in response.json()]


def upload_cv(client: TestClient) -> Any:
    files = {"file": ("cv.pdf", CV.read_bytes(), "application/pdf")}
    return client.post("/sources/cv", files=files)


def redeem(client: TestClient, code: str) -> Any:
    return client.post("/account/plan/redeem", json={"code": code})


def test_an_upgrade_raises_the_limits_at_once(
    client: TestClient, db_session: Session, org: dict[str, Any], uploads: None
) -> None:
    student = user_named(db_session, STUDENT)
    for _ in range(5):
        f.make_source(db_session, student, kind="certificate")
    [code] = make_codes(client)
    log_in(client, STUDENT)

    refused = upload_cv(client)
    assert refused.status_code == 403
    assert refused.json()["detail"]["code"] == "plan_limit_reached"

    upgraded = redeem(client, code.lower().replace("-", "- "))  # case and spaces don't matter
    assert upgraded.status_code == 200, upgraded.text
    plan = upgraded.json()
    assert plan["plan"] == "premium"
    assert plan["plan_expires_at"]
    assert {u["limit"]: u["max"] for u in plan["limits"]}["documents"] == 50

    assert upload_cv(client).status_code == 201


def test_only_a_platform_admin_makes_codes(client: TestClient, org: dict[str, Any]) -> None:
    log_in(client, STUDENT)
    response = client.post(
        "/admin/activation-codes", json={"audience": "student", "days": 30, "max_uses": 1}
    )
    assert response.status_code == 403
    codes = make_codes(client, count=3)
    assert len(set(codes)) == 3 and all(c.startswith("SG-") for c in codes)


def test_codes_that_cant_be_used(client: TestClient, org: dict[str, Any]) -> None:
    [single] = make_codes(client)
    [for_orgs] = make_codes(client, audience="organization")
    [late] = make_codes(client, valid_until=(datetime.now(UTC) - timedelta(days=1)).isoformat())
    [twice] = make_codes(client, max_uses=5)

    log_in(client, STUDENT)
    assert redeem(client, single).status_code == 200
    assert redeem(client, twice).status_code == 200
    log_in(client, EMPLOYER)
    cases = {
        "SG-NONE-XIST": (404, "code_not_found"),
        single: (409, "code_used_up"),  # its one use is gone
        late: (409, "code_used_up"),
        for_orgs: (422, "code_wrong_audience"),
    }
    for code, expected in cases.items():
        response = redeem(client, code)
        assert (response.status_code, response.json()["detail"]["code"]) == expected, code
    log_in(client, STUDENT)
    again = redeem(client, twice)
    assert (again.status_code, again.json()["detail"]["code"]) == (409, "code_already_redeemed")


def test_an_organization_admin_upgrades_the_organization(
    client: TestClient, org: dict[str, Any]
) -> None:
    [code] = make_codes(client, audience="organization")
    log_in(client, EMPLOYER)
    submit(client, org)
    submit(client, org)
    over = client.post(f"/organizations/{org['id']}/postings", json=POSTING)
    assert (over.status_code, over.json()["detail"]["limit"]) == (403, "active_postings")

    log_in(client, STUDENT)  # not a member: the organization is hidden (404)
    assert (
        client.post(f"/organizations/{org['id']}/plan/redeem", json={"code": code}).status_code
        == 404
    )
    log_in(client, EMPLOYER)
    upgraded = client.post(f"/organizations/{org['id']}/plan/redeem", json={"code": code})
    assert upgraded.status_code == 200, upgraded.text
    assert upgraded.json()["plan"] == "premium"
    submit(client, org)
    assert client.get(f"/organizations/{org['id']}/plan").json()["limits"][0]["used"] == 3


def test_premium_ends_and_a_second_code_adds_days(db_session: Session) -> None:
    admin = f.make_user(db_session, is_platform_admin=True)
    user = f.make_user(db_session)
    first, second = create_codes(
        db_session, admin, audience="student", days=30, max_uses=1, count=2
    )
    now = datetime(2026, 12, 1, tzinfo=UTC)
    redeem_for_user(db_session, user, first.code, now=now)
    redeem_for_user(db_session, user, second.code, now=now + timedelta(days=10))
    assert user.plan_expires_at == now + timedelta(days=60)  # added to the end, not to today

    assert plans.effective_plan(user, now + timedelta(days=59)) == "premium"
    assert plans.effective_plan(user, now + timedelta(days=60)) == "free"
    usage = plans.user_usage(db_session, user, now=now + timedelta(days=61))
    assert (usage.plan, usage.plan_expires_at, usage.limits[1].max) == ("free", None, 5)
