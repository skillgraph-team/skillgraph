"""Platform-admin endpoints (M13.2, D-023): verify organizations, read the audit log.
Every endpoint answers 403 `not_allowed` to anyone who isn't a platform admin.

GET  /admin/organizations?unverified=true    → 200 every organization (or only unverified ones)
POST /admin/organizations/{id}/verify        → 200 verified (never one the admin belongs to)
POST /admin/organizations/{id}/unverify      → 200 back to unverified
GET  /admin/audit?organization_id=...        → 200 the latest audit entries, newest first

Platform admin is granted only on the server: `python -m app.auth.admins grant <email>`.
"""

import uuid

from fastapi import APIRouter
from sqlalchemy.orm import Session

from app.api.current_user import CurrentUser
from app.api.organizations import ERRORS, http_error
from app.auth.permissions import require_platform_admin
from app.db.models import User
from app.db.session import DbSession
from app.services import audit
from app.services import organizations as service
from app.services.audit import AuditView
from app.services.organizations import OrganizationView

router = APIRouter(prefix="/admin", tags=["admin"])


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
