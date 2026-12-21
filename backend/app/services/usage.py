"""Usage numbers without tracking people (M16.8): counts of key product events per day,
for the business case. Nothing about who: no user id, address, device or cookie, and no
third-party tracker anywhere (the frontend loads nothing from other domains).

- `count(session, event)`: adds one to today's count, atomically (INSERT … ON CONFLICT),
  so two requests at the same moment both count. Called where the event happens:
  sign-up, a CV uploaded or a GitHub import, a profile built (by the rules, or by the
  agents when their run saved it), a match opened, a self-test or practical task finished.
- `summary(user, days)`: platform admins only; each of the last `days` days with every
  event's count (zeros included), and totals.
Flushes but never commits: the count is saved with the action it counts.
"""

from datetime import UTC, date, datetime, timedelta
from typing import get_args

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.auth.permissions import require_platform_admin
from app.db.models import UsageCount, User
from app.db.values import UsageEvent

EVENTS: tuple[str, ...] = get_args(UsageEvent)


class UsageDay(BaseModel):
    day: date
    counts: dict[str, int]


class UsageSummary(BaseModel):
    days: list[UsageDay]
    """Oldest first."""
    totals: dict[str, int]


def count(session: Session, event: UsageEvent, *, today: date | None = None) -> None:
    statement = insert(UsageCount).values(
        day=today or datetime.now(UTC).date(), event=event, count=1
    )
    session.execute(
        statement.on_conflict_do_update(
            index_elements=["day", "event"], set_={"count": UsageCount.count + 1}
        )
    )
    session.flush()


def summary(session: Session, user: User, days: int) -> UsageSummary:
    require_platform_admin(user)
    first = datetime.now(UTC).date() - timedelta(days=days - 1)
    by_day: dict[date, dict[str, int]] = {
        first + timedelta(days=n): dict.fromkeys(EVENTS, 0) for n in range(days)
    }
    for row in session.scalars(select(UsageCount).where(UsageCount.day >= first)):
        by_day[row.day][row.event] = row.count
    return UsageSummary(
        days=[UsageDay(day=d, counts=c) for d, c in sorted(by_day.items())],
        totals={e: sum(c[e] for c in by_day.values()) for e in EVENTS},
    )
