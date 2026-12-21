"""Contact requests (M14.5, D-025, docs/design/sharing.md §5).

Organization side (members of a verified employer, `require_employer`, M14.3):
- `request_contact(user, org_id, code, message, opportunity_id)`: to the student behind
  the organization's candidate code (they must still share their profile). One pending
  request per organization and student (`AlreadyRequestedError`), at most
  `REQUESTS_PER_DAY` a day per organization. Valid `EXPIRY_DAYS`. Audited
  `contact_requested`; the student gets an in-app notification.
- `organization_contacts(user, org_id)`: every request it sent, newest first, as the
  organization may see them: the candidate code, `pending`, `accepted` with `contact`
  (name, email, and GitHub only if the student ticked it), or `no_answer` for anything
  else. **Declined, expired, withdrawn and cancelled look exactly the same**, so a
  decline reveals nothing.

Student side: `my_requests`, `accept(share_github)`, `decline`, `withdraw` (an accepted
contact: the organization stops seeing the details). `on_sharing_off(student)` (called
when sharing turns off, M14.2) cancels pending requests and withdraws accepted ones.
Flushes, never commits.
"""

import uuid
from datetime import UTC, datetime, timedelta

from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import (
    AuditEntry,
    ContactRequest,
    Notification,
    Opportunity,
    Organization,
    Profile,
    User,
)
from app.opportunities.visibility import is_visible
from app.services import audit, plans
from app.services.candidates import RateLimitedError, candidate_code, require_employer, resolve

EXPIRY_DAYS = 30
REQUESTS_PER_DAY = 50


class AlreadyRequestedError(Exception):
    code = "already_requested"


class PostingNotFoundError(Exception):
    code = "posting_not_found"


class NotPendingError(Exception):
    code = "not_pending"


class RequestNotFoundError(Exception):
    code = "not_found"


class Contact(BaseModel):
    name: str | None
    email: str
    github: str | None


class SentRequest(BaseModel):
    id: uuid.UUID
    code: str
    status: str
    """`pending`, `accepted` or `no_answer`."""
    contact: Contact | None
    created_at: datetime


class IncomingRequest(BaseModel):
    id: uuid.UUID
    organization: str
    message: str
    posting: str | None
    status: str
    """`pending`, `accepted`, `declined`, `withdrawn`, `cancelled` or `expired`."""
    share_github: bool
    created_at: datetime
    expires_at: datetime


def request_contact(
    session: Session,
    user: User,
    org_id: uuid.UUID,
    code: str,
    message: str,
    opportunity_id: uuid.UUID | None,
    *,
    secret: str,
) -> SentRequest:
    require_employer(session, user, org_id)
    student_id = resolve(session, org_id, code, secret=secret)
    if opportunity_id is not None:
        _check_own_posting(session, org_id, opportunity_id)
    today = session.scalar(
        select(func.count())
        .select_from(AuditEntry)
        .where(
            AuditEntry.organization_id == org_id,
            AuditEntry.action == "contact_requested",
            AuditEntry.created_at >= datetime.now(UTC) - timedelta(days=1),
        )
    )
    if (today or 0) >= REQUESTS_PER_DAY:
        raise RateLimitedError(org_id)
    plans.check_organization(
        session, session.get_one(Organization, org_id), "contact_requests_per_week"
    )
    now = datetime.now(UTC)
    pending = session.scalar(
        select(ContactRequest.id).where(
            ContactRequest.organization_id == org_id,
            ContactRequest.student_id == student_id,
            ContactRequest.status == "pending",
            ContactRequest.expires_at > now,
        )
    )
    if pending is not None:
        raise AlreadyRequestedError(code)
    row = ContactRequest(
        organization_id=org_id, sender_id=user.id, student_id=student_id, message=message,
        opportunity_id=opportunity_id, expires_at=now + timedelta(days=EXPIRY_DAYS),
    )  # fmt: skip
    session.add(row)
    session.flush()
    session.add(Notification(user_id=student_id, kind="contact_request", contact_request_id=row.id))
    audit.record(session, "contact_requested", actor=user.id, organization=org_id,
                 target=student_id, details={"code": code})  # fmt: skip
    return _sent(session, row, code)


def _check_own_posting(session: Session, org_id: uuid.UUID, opportunity_id: uuid.UUID) -> None:
    """A request may name only one of the organization's own postings that students can
    see: never another organization's, nor a pending, rejected or withdrawn one."""
    posting = session.get(Opportunity, opportunity_id)
    if posting is None or posting.organization_id != org_id or not is_visible(posting):
        raise PostingNotFoundError(opportunity_id)


def organization_contacts(
    session: Session, user: User, org_id: uuid.UUID, *, secret: str
) -> list[SentRequest]:
    require_employer(session, user, org_id)
    rows = session.scalars(
        select(ContactRequest)
        .where(ContactRequest.organization_id == org_id)
        .order_by(ContactRequest.created_at.desc())
    )
    return [_sent(session, r, candidate_code(secret, org_id, r.student_id)) for r in rows]


def my_requests(session: Session, student: User) -> list[IncomingRequest]:
    rows = session.execute(
        select(ContactRequest, Organization, Opportunity)
        .join(Organization, Organization.id == ContactRequest.organization_id)
        .outerjoin(Opportunity, Opportunity.id == ContactRequest.opportunity_id)
        .where(ContactRequest.student_id == student.id)
        .order_by(ContactRequest.created_at.desc())
    ).all()
    return [
        IncomingRequest(
            id=r.id, organization=org.name, message=r.message,
            posting=posting.title if posting else None, status=_student_status(r),
            share_github=r.share_github, created_at=r.created_at, expires_at=r.expires_at,
        )
        for r, org, posting in rows
    ]  # fmt: skip


def accept(session: Session, student: User, request_id: uuid.UUID, *, share_github: bool) -> None:
    row = _pending(session, student, request_id)
    row.status, row.share_github, row.answered_at = "accepted", share_github, datetime.now(UTC)
    session.flush()


def decline(session: Session, student: User, request_id: uuid.UUID) -> None:
    row = _pending(session, student, request_id)
    row.status, row.answered_at = "declined", datetime.now(UTC)
    session.flush()


def withdraw(session: Session, student: User, request_id: uuid.UUID) -> None:
    row = _own(session, student, request_id)
    if row.status != "accepted":
        raise NotPendingError(request_id)
    row.status = "withdrawn"
    session.flush()


def on_sharing_off(session: Session, student_id: uuid.UUID) -> None:
    for row in session.scalars(
        select(ContactRequest).where(
            ContactRequest.student_id == student_id,
            ContactRequest.status.in_(("pending", "accepted")),
        )
    ):
        row.status = "cancelled" if row.status == "pending" else "withdrawn"
    session.flush()


def _student_status(row: ContactRequest) -> str:
    if row.status == "pending" and row.expires_at <= datetime.now(UTC):
        return "expired"
    return row.status


def _own(session: Session, student: User, request_id: uuid.UUID) -> ContactRequest:
    row = session.get(ContactRequest, request_id)
    if row is None or row.student_id != student.id:
        raise RequestNotFoundError(request_id)
    return row


def _pending(session: Session, student: User, request_id: uuid.UUID) -> ContactRequest:
    row = _own(session, student, request_id)
    if _student_status(row) != "pending":
        raise NotPendingError(request_id)
    return row


def _sent(session: Session, row: ContactRequest, code: str) -> SentRequest:
    status = _student_status(row)
    contact = None
    if status == "accepted":
        student = session.get_one(User, row.student_id)
        profile = session.scalar(select(Profile).where(Profile.user_id == row.student_id))
        github = profile.github_username if profile and row.share_github else None
        contact = Contact(
            name=profile.display_name if profile else None,
            email=student.email,
            github=f"https://github.com/{github}" if github else None,
        )
    shown = status if status in ("pending", "accepted") else "no_answer"
    return SentRequest(
        id=row.id, code=code, status=shown, contact=contact, created_at=row.created_at
    )
