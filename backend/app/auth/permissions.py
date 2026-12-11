"""The one permission check for organization features (M13.2, D-023, docs/design/roles.md).

Every endpoint that acts for an organization calls one of these, so roles are checked the
same way everywhere:

- `require_member(session, user, org_id)`: the caller belongs to the organization (any
  role). Platform admins pass too. Returns the caller's membership (None for a platform
  admin who isn't a member).
- `require_admin(session, user, org_id)`: the caller is one of its admins.
- `require_verified(organization)`: for features that reach students' data (M14, M15).
- `require_platform_admin(user)`.

Someone who isn't a member gets `OrganizationNotFoundError` (404 `not_found`), so the
existence of an organization isn't revealed to outsiders; a member without the right
role gets `NotAllowedError` (403 `not_allowed`).
"""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Membership, Organization, User


class OrganizationNotFoundError(Exception):
    code = "not_found"


class NotAllowedError(Exception):
    code = "not_allowed"


def membership_of(session: Session, user: User, org_id: uuid.UUID) -> Membership | None:
    return session.scalar(
        select(Membership).where(
            Membership.user_id == user.id, Membership.organization_id == org_id
        )
    )


def require_member(session: Session, user: User, org_id: uuid.UUID) -> Membership | None:
    if session.get(Organization, org_id) is None:
        raise OrganizationNotFoundError(org_id)
    membership = membership_of(session, user, org_id)
    if membership is None and not user.is_platform_admin:
        raise OrganizationNotFoundError(org_id)
    return membership


def require_admin(session: Session, user: User, org_id: uuid.UUID) -> Membership:
    membership = require_member(session, user, org_id)
    if membership is None or membership.role != "admin":
        raise NotAllowedError(org_id)
    return membership


def require_verified(organization: Organization) -> None:
    if organization.verified_at is None:
        raise NotAllowedError(organization.id)


def require_platform_admin(user: User) -> None:
    if not user.is_platform_admin:
        raise NotAllowedError(user.id)
