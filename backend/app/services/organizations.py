"""Organizations and their members (M13.2, D-023, docs/design/roles.md).

Every function checks the caller's role with app/auth/permissions.py first, and records
sensitive actions in the audit log (app/services/audit.py):

- `create(user, name, kind)`: any signed-in user; they become its first admin. Unverified.
- `list_mine(user)`: the organizations the caller belongs to, with their role.
- `detail(user, org_id)`: members (and platform admins) see the organization and its members.
- `rename`, `add_member` (an existing account, by email), `change_role`,
  `remove_member`: organization admins. A member may also remove themselves (leave).
  An organization always keeps at least one admin (`LastAdminError`).
- `list_all`, `set_verified`: platform admins only (admins can't verify their own).

Like the other services this flushes but never commits.
"""

import uuid
from datetime import UTC, datetime

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.permissions import (
    NotAllowedError,
    OrganizationNotFoundError,
    require_admin,
    require_member,
    require_platform_admin,
)
from app.db.models import Membership, Organization, User
from app.db.values import AuditAction, MemberRole, OrganizationKind
from app.services import audit


class UserNotFoundError(Exception):
    code = "user_not_found"


class AlreadyMemberError(Exception):
    code = "already_member"


class LastAdminError(Exception):
    """The change would leave the organization without an admin."""

    code = "last_admin"


class OrganizationView(BaseModel):
    id: uuid.UUID
    name: str
    kind: OrganizationKind
    verified: bool
    verified_at: datetime | None
    created_at: datetime
    my_role: MemberRole | None
    """The caller's role; None for a platform admin who isn't a member."""


class MemberView(BaseModel):
    user_id: uuid.UUID
    email: str
    role: MemberRole


class OrganizationDetail(OrganizationView):
    members: list[MemberView]


def create(session: Session, user: User, name: str, kind: OrganizationKind) -> OrganizationView:
    org = Organization(name=name, kind=kind)
    session.add(org)
    session.flush()
    session.add(Membership(user_id=user.id, organization_id=org.id, role="admin"))
    session.flush()
    audit.record(session, "organization_created", actor=user.id, organization=org.id)
    return _view(org, "admin")


def list_mine(session: Session, user: User) -> list[OrganizationView]:
    rows = session.execute(
        select(Organization, Membership.role)
        .join(Membership, Membership.organization_id == Organization.id)
        .where(Membership.user_id == user.id)
        .order_by(Organization.name)
    ).all()
    return [_view(org, role) for org, role in rows]


def detail(session: Session, user: User, org_id: uuid.UUID) -> OrganizationDetail:
    membership = require_member(session, user, org_id)
    org = session.get(Organization, org_id)
    assert org is not None
    members = session.execute(
        select(Membership, User.email)
        .join(User, User.id == Membership.user_id)
        .where(Membership.organization_id == org_id)
        .order_by(Membership.role, User.email)
    ).all()
    return OrganizationDetail(
        **_view(org, membership.role if membership else None).model_dump(),
        members=[MemberView(user_id=m.user_id, email=email, role=m.role) for m, email in members],
    )


def rename(session: Session, user: User, org_id: uuid.UUID, name: str) -> OrganizationView:
    membership = require_admin(session, user, org_id)
    org = session.get(Organization, org_id)
    assert org is not None
    org.name = name
    session.flush()
    audit.record(session, "organization_renamed", actor=user.id, organization=org_id)
    return _view(org, membership.role)


def add_member(
    session: Session, user: User, org_id: uuid.UUID, email: str, role: MemberRole
) -> MemberView:
    require_admin(session, user, org_id)
    added = session.scalar(select(User).where(User.email == email.strip().lower()))
    if added is None:
        raise UserNotFoundError(email)
    if _membership(session, added.id, org_id) is not None:
        raise AlreadyMemberError(email)
    session.add(Membership(user_id=added.id, organization_id=org_id, role=role))
    session.flush()
    audit.record(
        session,
        "member_added",
        actor=user.id,
        organization=org_id,
        target=added.id,
        details={"role": role},
    )
    return MemberView(user_id=added.id, email=added.email, role=role)


def change_role(
    session: Session, user: User, org_id: uuid.UUID, member_id: uuid.UUID, role: MemberRole
) -> MemberView:
    require_admin(session, user, org_id)
    membership = _membership(session, member_id, org_id)
    if membership is None:
        raise UserNotFoundError(member_id)
    if membership.role == "admin" and role != "admin":
        _keep_an_admin(session, org_id)
    membership.role = role
    session.flush()
    audit.record(
        session,
        "member_role_changed",
        actor=user.id,
        organization=org_id,
        target=member_id,
        details={"role": role},
    )
    target = session.get(User, member_id)
    assert target is not None
    return MemberView(user_id=member_id, email=target.email, role=role)


def remove_member(session: Session, user: User, org_id: uuid.UUID, member_id: uuid.UUID) -> None:
    if member_id == user.id:
        require_member(session, user, org_id)  # leaving needs no admin rights
    else:
        require_admin(session, user, org_id)
    membership = _membership(session, member_id, org_id)
    if membership is None:
        raise UserNotFoundError(member_id)
    if membership.role == "admin":
        _keep_an_admin(session, org_id)
    session.delete(membership)
    session.flush()
    audit.record(session, "member_removed", actor=user.id, organization=org_id, target=member_id)


def list_all(session: Session, user: User, *, unverified_only: bool) -> list[OrganizationView]:
    require_platform_admin(user)
    query = select(Organization).order_by(Organization.created_at.desc())
    if unverified_only:
        query = query.where(Organization.verified_at.is_(None))
    return [_view(org, None) for org in session.scalars(query)]


def set_verified(
    session: Session, user: User, org_id: uuid.UUID, verified: bool
) -> OrganizationView:
    require_platform_admin(user)
    org = session.get(Organization, org_id)
    if org is None:
        raise OrganizationNotFoundError(org_id)
    if _membership(session, user.id, org_id) is not None:
        raise NotAllowedError(org_id)  # nobody verifies their own organization
    org.verified_at = datetime.now(UTC) if verified else None
    session.flush()
    action: AuditAction = "organization_verified" if verified else "organization_unverified"
    audit.record(session, action, actor=user.id, organization=org_id)
    return _view(org, None)


def _membership(session: Session, user_id: uuid.UUID, org_id: uuid.UUID) -> Membership | None:
    return session.scalar(
        select(Membership).where(
            Membership.user_id == user_id, Membership.organization_id == org_id
        )
    )


def _keep_an_admin(session: Session, org_id: uuid.UUID) -> None:
    # Locked: two admins demoting each other at once can't both see "two admins left".
    admins = session.scalars(
        select(Membership.id)
        .where(Membership.organization_id == org_id, Membership.role == "admin")
        .with_for_update()
    ).all()
    if len(admins) <= 1:
        raise LastAdminError(org_id)


def _view(org: Organization, role: str | None) -> OrganizationView:
    return OrganizationView(
        id=org.id,
        name=org.name,
        kind=org.kind,
        verified=org.verified_at is not None,
        verified_at=org.verified_at,
        created_at=org.created_at,
        my_role=role,
    )
