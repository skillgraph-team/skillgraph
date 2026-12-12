"""Platform-admin endpoints (M13.2, D-023): verify organizations, moderate employer
postings (M13.3), read the audit log.
Every endpoint answers 403 `not_allowed` to anyone who isn't a platform admin.

GET  /admin/organizations?unverified=true    → 200 every organization (or only unverified ones)
POST /admin/organizations/{id}/verify        → 200 verified (never one the admin belongs to)
POST /admin/organizations/{id}/unverify      → 200 back to unverified
GET  /admin/postings?status=pending          → 200 postings submitted by organizations,
                                               newest first (optionally one status)
POST /admin/postings/{id}/approve            → 200 approved; its requirements are read
                                               with the rules, so it's matched at once
POST /admin/postings/{id}/reject             → 200 rejected. Body: `{"reason"}`: spam /
                                               suspected_scam / not_entry_level /
                                               incomplete / duplicate / other
GET  /admin/audit?organization_id=...        → 200 the latest audit entries, newest first
GET  /admin/usage?days=30                    → 200 counts of key events per day, no person
                                               (M16.8): `{days: [{day, counts}], totals}`

Postings: 404 `posting_not_found`, 409 `not_pending` (already decided), 403
`not_allowed` for a posting of an organization the admin belongs to.

Platform admin is granted only on the server: `python -m app.auth.admins grant <email>`.
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Query
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from app.api.current_user import CurrentUser
from app.api.organizations import ERRORS, http_error
from app.auth.permissions import require_platform_admin
from app.db.models import User
from app.db.session import DbSession
from app.db.values import PostingStatus, RejectionReason
from app.services import audit, posting_moderation, usage
from app.services import organizations as service
from app.services.audit import AuditView
from app.services.employer_postings import PostingView
from app.services.organizations import OrganizationView
from app.services.usage import UsageSummary

router = APIRouter(prefix="/admin", tags=["admin"])


class RejectIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: RejectionReason


@router.get("/organizations")
def list_organizations(
    user: CurrentUser, session: DbSession, unverified: bool = False
) -> list[OrganizationView]:
    try:
        return service.list_all(session, user, unverified_only=unverified)
    except tuple(ERRORS) as error:
        raise http_error(error) from None


@router.post("/organizations/{org_id}/verify")
def verify(org_id: uuid.UUID, user: CurrentUser, session: DbSession) -> OrganizationView:
    return _set(session, user, org_id, verified=True)


@router.post("/organizations/{org_id}/unverify")
def unverify(org_id: uuid.UUID, user: CurrentUser, session: DbSession) -> OrganizationView:
    return _set(session, user, org_id, verified=False)


@router.get("/postings")
def list_postings(
    user: CurrentUser, session: DbSession, status: PostingStatus | None = None
) -> list[PostingView]:
    try:
        return posting_moderation.list_submitted(session, user, status)
    except tuple(ERRORS) as error:
        raise http_error(error) from None


@router.post("/postings/{posting_id}/approve")
def approve(posting_id: uuid.UUID, user: CurrentUser, session: DbSession) -> PostingView:
    try:
        posting = posting_moderation.approve(session, user, posting_id)
    except tuple(ERRORS) as error:
        raise http_error(error) from None
    session.commit()
    return posting


@router.post("/postings/{posting_id}/reject")
def reject(
    posting_id: uuid.UUID, body: RejectIn, user: CurrentUser, session: DbSession
) -> PostingView:
    try:
        posting = posting_moderation.reject(session, user, posting_id, body.reason)
    except tuple(ERRORS) as error:
        raise http_error(error) from None
    session.commit()
    return posting


@router.get("/usage")
def usage_summary(
    user: CurrentUser, session: DbSession, days: Annotated[int, Query(ge=1, le=365)] = 30
) -> UsageSummary:
    try:
        return usage.summary(session, user, days)
    except tuple(ERRORS) as error:
        raise http_error(error) from None


@router.get("/audit")
def audit_log(
    user: CurrentUser, session: DbSession, organization_id: uuid.UUID | None = None
) -> list[AuditView]:
    try:
        require_platform_admin(user)
    except tuple(ERRORS) as error:
        raise http_error(error) from None
    return audit.entries(session, organization=organization_id)


def _set(session: Session, user: User, org_id: uuid.UUID, *, verified: bool) -> OrganizationView:
    try:
        view = service.set_verified(session, user, org_id, verified)
    except tuple(ERRORS) as error:
        raise http_error(error) from None
    session.commit()
    return view
