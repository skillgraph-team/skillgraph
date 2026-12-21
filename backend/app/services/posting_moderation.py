"""Moderation of employer postings by platform admins (M13.3).

- `list_submitted(user, status)`: every posting an organization submitted (curated ones
  aren't moderated), newest first, optionally only one status (`pending` to review).
- `approve(user, posting_id)`: the posting becomes `approved`, `posted_on` is today, and
  its requirements are read with the rules (System A) at once, so matching can use it
  straight away. The Opportunity Agent reads it the next time
  `python -m app.opportunities.extract --system agent` runs, as for curated postings.
- `reject(user, posting_id, reason)`: `rejected`, with a reason code. The employer can
  edit it, which sends it back to `pending`.

Only `pending` postings can be decided (`NotPendingError`). A platform admin never
decides for an organization they belong to (`NotAllowedError`), like verification
(D-023). Every decision is in the audit log. Flushes but never commits.
"""

import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.permissions import NotAllowedError, membership_of, require_platform_admin
from app.db.models import Opportunity, User
from app.db.values import PostingStatus, RejectionReason
from app.services import audit
from app.services.employer_postings import PostingNotFoundError, PostingView, view
from app.services.opportunity_requirements import save_requirements
from app.skills.index import load_index
from app.skills.posting_finder import find_requirements


class NotPendingError(Exception):
    code = "not_pending"


def list_submitted(
    session: Session, user: User, status: PostingStatus | None = None
) -> list[PostingView]:
    require_platform_admin(user)
    query = (
        select(Opportunity)
        .where(Opportunity.organization_id.is_not(None))
        .order_by(Opportunity.created_at.desc(), Opportunity.id)
    )
    if status is not None:
        query = query.where(Opportunity.status == status)
    return [view(row) for row in session.scalars(query)]


def approve(session: Session, user: User, posting_id: uuid.UUID) -> PostingView:
    posting = _pending(session, user, posting_id)
    posting.status, posting.rejection_reason = "approved", None
    posting.posted_on = datetime.now(UTC).date()
    found = find_requirements(posting.description, load_index(session))
    save_requirements(session, posting.id, found, produced_by="rules")
    audit.record(
        session,
        "posting_approved",
        actor=user.id,
        organization=posting.organization_id,
        details={"posting_id": str(posting.id)},
    )
    return view(posting)


def reject(
    session: Session, user: User, posting_id: uuid.UUID, reason: RejectionReason
) -> PostingView:
    posting = _pending(session, user, posting_id)
    posting.status, posting.rejection_reason = "rejected", reason
    session.flush()
    audit.record(
        session,
        "posting_rejected",
        actor=user.id,
        organization=posting.organization_id,
        details={"posting_id": str(posting.id), "reason": reason},
    )
    return view(posting)


def _pending(session: Session, user: User, posting_id: uuid.UUID) -> Opportunity:
    require_platform_admin(user)
    posting = session.get(Opportunity, posting_id)
    if posting is None or posting.organization_id is None:
        raise PostingNotFoundError(posting_id)
    if membership_of(session, user, posting.organization_id) is not None:
        raise NotAllowedError(posting_id)  # nobody moderates their own organization
    if posting.status != "pending":
        raise NotPendingError(posting_id)
    return posting
