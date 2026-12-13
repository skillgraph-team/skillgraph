"""View entries are kept 12 months, then deleted (docs/design/sharing.md §4). Needs the
test database.

`delete_old_views` removes `profile_viewed` and `profile_listed` audit entries older than
`VIEWS_KEPT_DAYS`, keeps newer ones, and never touches the other audit actions.
"""

from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import AuditEntry
from app.db.values import AuditAction
from app.services.sharing import VIEWS_KEPT_DAYS, delete_old_views

NOW = datetime(2026, 12, 13, 12, 0, tzinfo=UTC)


def add(session: Session, action: AuditAction, days_ago: int) -> None:
    session.add(AuditEntry(action=action, details={}, created_at=NOW - timedelta(days=days_ago)))
    session.flush()


def actions_left(session: Session) -> list[tuple[str, int]]:
    rows = session.execute(select(AuditEntry.action, AuditEntry.created_at)).all()
    return sorted((action, (NOW - at).days) for action, at in rows)


def test_deletes_views_older_than_12_months(db_session: Session) -> None:
    add(db_session, "profile_viewed", VIEWS_KEPT_DAYS + 1)
    add(db_session, "profile_listed", VIEWS_KEPT_DAYS + 30)
    add(db_session, "profile_viewed", VIEWS_KEPT_DAYS - 1)
    add(db_session, "profile_listed", 0)

    assert delete_old_views(db_session, now=NOW) == 2
    assert actions_left(db_session) == [
        ("profile_listed", 0),
        ("profile_viewed", VIEWS_KEPT_DAYS - 1),
    ]


def test_keeps_other_audit_entries_however_old(db_session: Session) -> None:
    add(db_session, "contact_requested", VIEWS_KEPT_DAYS * 3)
    add(db_session, "organization_verified", VIEWS_KEPT_DAYS * 3)

    assert delete_old_views(db_session, now=NOW) == 0
    assert len(actions_left(db_session)) == 2


def test_nothing_to_delete(db_session: Session) -> None:
    assert delete_old_views(db_session, now=NOW) == 0
