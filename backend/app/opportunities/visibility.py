"""Which postings students and matching may see (M13.3): the one rule, used everywhere.

A posting is visible when it is `approved` and still open (no `closes_on`, or not
passed). Pending, rejected and withdrawn postings, and closed ones, are never listed,
searched, opened, matched or read by an agent; saved matches with them are hidden.

    select(Opportunity).where(visible())

`display_status(posting)` is what employers and admins see: the stored status, except
that an approved posting past its `closes_on` shows as `expired`. Expiry isn't stored,
so it can't get out of step with the date.
"""

from datetime import UTC, date, datetime
from typing import Literal

from sqlalchemy import ColumnElement, and_, or_

from app.db.models import Opportunity
from app.db.values import PostingStatus

DisplayStatus = PostingStatus | Literal["expired"]


def visible(today: date | None = None) -> ColumnElement[bool]:
    today = today or datetime.now(UTC).date()
    return and_(
        Opportunity.status == "approved",
        or_(Opportunity.closes_on.is_(None), Opportunity.closes_on >= today),
    )


def is_visible(posting: Opportunity, today: date | None = None) -> bool:
    return display_status(posting, today) == "approved"


def display_status(posting: Opportunity, today: date | None = None) -> DisplayStatus:
    today = today or datetime.now(UTC).date()
    if posting.status == "approved" and posting.closes_on is not None and posting.closes_on < today:
        return "expired"
    status: PostingStatus = posting.status  # type: ignore[assignment]
    return status
