"""Usage numbers without tracking people (M16.8). Needs the test database.

- The table has no column that could name a person: day, event, count.
- Key events add one to today's count; the summary is for platform admins only.
"""

from datetime import date, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import inspect, select
from sqlalchemy.orm import Session

from app.db.models import UsageCount, User
from app.services import usage
from tests.api.test_profile import PASSWORD, error_code, log_in, sign_up
from tests.db.factories import make_skill


def today_count(session: Session, event: str) -> int:
    row = session.get(UsageCount, (date.today(), event))
    return row.count if row else 0


def test_the_table_cannot_name_anyone(db_session: Session) -> None:
    columns = {c["name"] for c in inspect(db_session.connection()).get_columns("usage_counts")}
    assert columns == {"day", "event", "count"}


def test_counting_adds_one_to_the_days_total(db_session: Session) -> None:
    usage.count(db_session, "match_opened")
    usage.count(db_session, "match_opened")
    usage.count(db_session, "match_opened", today=date.today() - timedelta(days=1))
    assert today_count(db_session, "match_opened") == 2


def test_key_events_are_counted(client: TestClient, db_session: Session) -> None:
    sign_up(client, "a@example.com")
    sign_up(client, "b@example.com")
    assert today_count(db_session, "signed_up") == 2
    make_skill(db_session, id="python")
    assert client.post("/skills/build").status_code == 200
    assert today_count(db_session, "profile_built") == 1


def test_only_platform_admins_read_the_summary(client: TestClient, db_session: Session) -> None:
    sign_up(client, "staff@example.com")
    usage.count(db_session, "source_added", today=date.today() - timedelta(days=2))
    refused = client.get("/admin/usage")
    assert refused.status_code == 403 and error_code(refused) == "not_allowed"
    staff = db_session.scalars(select(User).where(User.email == "staff@example.com")).one()
    staff.is_platform_admin = True
    db_session.flush()
    log_in(client, "staff@example.com")
    body = client.get("/admin/usage", params={"days": 7}).json()
    assert body["totals"]["signed_up"] == 1 and body["totals"]["source_added"] == 1
    assert body["totals"]["match_opened"] == 0
    days = {d["day"]: d["counts"] for d in body["days"]}
    assert days[(date.today() - timedelta(days=2)).isoformat()]["source_added"] == 1
    assert "@" not in str(body) and PASSWORD not in str(body)
