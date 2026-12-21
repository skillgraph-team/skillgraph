"""Postings submitted by employers (M13.3): submit, list, edit, withdraw.

Roles are checked with app/auth/permissions.py, and every change is in the audit log:

- `submit(user, org_id, fields)`: any member of a **verified employer**. The posting
  starts `pending`; students never see it until a platform admin approves it
  (app/services/posting_moderation.py).
- `list_for_organization(user, org_id)`: members see all their organization's
  postings, with the status as `display_status` gives it (`expired` when closed).
- `edit(...)`: a member of a verified employer. The posting goes back to `pending` (a
  platform admin checks the new text) and its requirements are removed: they described
  the old text, and approval reads them again.
- `withdraw(...)`: any member, even of an organization no longer verified. Final: a
  withdrawn posting can't be edited (`PostingWithdrawnError`).

A posting of another organization is `PostingNotFoundError`, as if it didn't exist.
Like the other services this flushes but never commits.
"""

import uuid
from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, HttpUrl, StringConstraints
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.auth.permissions import NotAllowedError, require_member, require_verified
from app.db.models import Opportunity, OpportunityRequirement, Organization, User
from app.db.values import OpportunityKind, RejectionReason
from app.opportunities.quality import quality_problems
from app.opportunities.visibility import DisplayStatus, display_status
from app.services import audit, plans


class PostingNotFoundError(Exception):
    code = "posting_not_found"


class PostingWithdrawnError(Exception):
    code = "posting_withdrawn"


Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20000)]
Place = Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)]
PostingLanguage = Literal["en", "fr"]
"""Postings are matched in English and French only."""


class PostingFields(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Title
    kind: OpportunityKind
    description: Text
    language: PostingLanguage
    location: Place | None = None
    url: HttpUrl | None = None
    closes_on: date | None = None


class PostingChanges(BaseModel):
    """Only the fields given are changed."""

    model_config = ConfigDict(extra="forbid")

    title: Title | None = None
    kind: OpportunityKind | None = None
    description: Text | None = None
    language: PostingLanguage | None = None
    location: Place | None = None
    url: HttpUrl | None = None
    closes_on: date | None = None


class PostingView(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID | None
    organization: str
    title: str
    kind: OpportunityKind
    description: str
    language: str
    location: str | None
    url: str | None
    posted_on: date | None
    """The day it was approved."""
    closes_on: date | None
    status: DisplayStatus
    rejection_reason: RejectionReason | None
    created_at: datetime
    quality_flags: list[str]
    """For moderators (M13.5): `short_description` when the text is under 200 characters."""


def view(posting: Opportunity) -> PostingView:
    return PostingView.model_validate(
        {
            **{
                name: getattr(posting, name)
                for name in PostingView.model_fields
                if name != "quality_flags"
            },
            "status": display_status(posting),
            "quality_flags": quality_problems(posting.description),
        }
    )


def submit(session: Session, user: User, org_id: uuid.UUID, fields: PostingFields) -> PostingView:
    org = _employer(session, user, org_id)
    plans.check_organization(session, org, "active_postings")  # M16.1
    posting = Opportunity(
        **fields.model_dump(exclude={"url"}),
        url=str(fields.url) if fields.url else None,
        organization=org.name,
        organization_id=org.id,
        submitted_by=user.id,
        status="pending",
    )
    session.add(posting)
    session.flush()
    _record(session, "posting_submitted", user, posting)
    return view(posting)


def list_for_organization(session: Session, user: User, org_id: uuid.UUID) -> list[PostingView]:
    require_member(session, user, org_id)
    rows = session.scalars(
        select(Opportunity)
        .where(Opportunity.organization_id == org_id)
        .order_by(Opportunity.created_at.desc(), Opportunity.id)
    )
    return [view(row) for row in rows]


def edit(
    session: Session,
    user: User,
    org_id: uuid.UUID,
    posting_id: uuid.UUID,
    changes: PostingChanges,
) -> PostingView:
    org = _employer(session, user, org_id)
    posting = _own(session, org_id, posting_id)
    if posting.status == "withdrawn":
        raise PostingWithdrawnError(posting_id)
    if posting.status == "rejected":  # it becomes pending again: active once more
        plans.check_organization(session, org, "active_postings")
    for name, value in changes.model_dump(exclude_unset=True).items():
        setattr(posting, name, str(value) if name == "url" and value else value)
    posting.organization = org.name
    posting.status, posting.rejection_reason = "pending", None
    session.execute(
        delete(OpportunityRequirement).where(OpportunityRequirement.opportunity_id == posting.id)
    )
    session.flush()
    _record(session, "posting_edited", user, posting)
    return view(posting)


def withdraw(session: Session, user: User, org_id: uuid.UUID, posting_id: uuid.UUID) -> PostingView:
    require_member(session, user, org_id)
    posting = _own(session, org_id, posting_id)
    if posting.status != "withdrawn":
        posting.status = "withdrawn"
        session.flush()
        _record(session, "posting_withdrawn", user, posting)
    return view(posting)


def _employer(session: Session, user: User, org_id: uuid.UUID) -> Organization:
    """The organization, if the caller is a member and it is a verified employer."""
    require_member(session, user, org_id)
    org = session.get(Organization, org_id)
    assert org is not None  # require_member checked it exists
    require_verified(org)
    if org.kind != "employer":
        raise NotAllowedError(org_id)
    return org


def _own(session: Session, org_id: uuid.UUID, posting_id: uuid.UUID) -> Opportunity:
    posting = session.get(Opportunity, posting_id)
    if posting is None or posting.organization_id != org_id:
        raise PostingNotFoundError(posting_id)
    return posting


def _record(
    session: Session,
    action: Literal["posting_submitted", "posting_edited", "posting_withdrawn"],
    user: User,
    posting: Opportunity,
) -> None:
    audit.record(
        session,
        action,
        actor=user.id,
        organization=posting.organization_id,
        details={"posting_id": str(posting.id)},
    )
