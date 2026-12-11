"""Organizations and their members (M13.2, D-023). Roles are checked in
app/services/organizations.py with app/auth/permissions.py.

POST   /organizations                 → 201 a new organization, the caller its admin.
                                        Body: `{"name", "kind"}` (employer / university /
                                        training_center)
GET    /organizations                 → 200 the caller's organizations, with `my_role`
GET    /organizations/{id}            → 200 one, with its members (members, platform admins)
PATCH  /organizations/{id}            → 200 renamed. Body: `{"name"}` (admins)
POST   /organizations/{id}/members    → 201 an existing account added (admins).
                                        Body: `{"email", "role"}`
PATCH  /organizations/{id}/members/{user_id} → 200 role changed. Body: `{"role"}` (admins)
DELETE /organizations/{id}/members/{user_id} → 204 removed (admins), or leaving (oneself)

Errors (body `{"detail": {"code": ...}}`):
- 404 `not_found`: no such organization, or the caller isn't a member (outsiders can't
  tell whether it exists)
- 403 `not_allowed`: a member without the admin role
- 404 `user_not_found`: no account with that email, or not a member
- 409 `already_member`; 409 `last_admin`: an organization always keeps one admin
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, ConfigDict, StringConstraints

from app.api.auth import Email
from app.api.current_user import CurrentUser
from app.auth.permissions import NotAllowedError, OrganizationNotFoundError
from app.db.session import DbSession
from app.db.values import MemberRole, OrganizationKind
from app.services import organizations as service
from app.services.employer_postings import PostingNotFoundError, PostingWithdrawnError
from app.services.organizations import MemberView, OrganizationDetail, OrganizationView
from app.services.posting_moderation import NotPendingError

router = APIRouter(prefix="/organizations", tags=["organizations"])

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


class CreateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Name
    kind: OrganizationKind


class RenameIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Name


class MemberIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: Email
    role: MemberRole = "member"


class RoleIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: MemberRole


ERRORS: dict[type[Exception], int] = {
    OrganizationNotFoundError: status.HTTP_404_NOT_FOUND,
    service.UserNotFoundError: status.HTTP_404_NOT_FOUND,
    NotAllowedError: status.HTTP_403_FORBIDDEN,
    service.AlreadyMemberError: status.HTTP_409_CONFLICT,
    service.LastAdminError: status.HTTP_409_CONFLICT,
    PostingNotFoundError: status.HTTP_404_NOT_FOUND,
    PostingWithdrawnError: status.HTTP_409_CONFLICT,
    NotPendingError: status.HTTP_409_CONFLICT,
}
"""Every organization error and its HTTP status; postings (M13.3) share the table."""


def http_error(error: Exception) -> HTTPException:
    """The HTTP answer for an organization error (also used by app/api/admin.py)."""
    code: str = getattr(error, "code", "unknown")
    return HTTPException(ERRORS.get(type(error), 500), detail={"code": code})


@router.post("", status_code=status.HTTP_201_CREATED)
def create(body: CreateIn, user: CurrentUser, session: DbSession) -> OrganizationView:
    view = service.create(session, user, body.name, body.kind)
    session.commit()
    return view


@router.get("")
def list_mine(user: CurrentUser, session: DbSession) -> list[OrganizationView]:
    return service.list_mine(session, user)


@router.get("/{org_id}")
def detail(org_id: uuid.UUID, user: CurrentUser, session: DbSession) -> OrganizationDetail:
    try:
        return service.detail(session, user, org_id)
    except tuple(ERRORS) as error:
        raise http_error(error) from None


@router.patch("/{org_id}")
def rename(
    org_id: uuid.UUID, body: RenameIn, user: CurrentUser, session: DbSession
) -> OrganizationView:
    try:
        view = service.rename(session, user, org_id, body.name)
    except tuple(ERRORS) as error:
        raise http_error(error) from None
    session.commit()
    return view


@router.post("/{org_id}/members", status_code=status.HTTP_201_CREATED)
def add_member(
    org_id: uuid.UUID, body: MemberIn, user: CurrentUser, session: DbSession
) -> MemberView:
    try:
        view = service.add_member(session, user, org_id, body.email, body.role)
    except tuple(ERRORS) as error:
        raise http_error(error) from None
    session.commit()
    return view


@router.patch("/{org_id}/members/{member_id}")
def change_role(
    org_id: uuid.UUID, member_id: uuid.UUID, body: RoleIn, user: CurrentUser, session: DbSession
) -> MemberView:
    try:
        view = service.change_role(session, user, org_id, member_id, body.role)
    except tuple(ERRORS) as error:
        raise http_error(error) from None
    session.commit()
    return view


@router.delete("/{org_id}/members/{member_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_member(
    org_id: uuid.UUID, member_id: uuid.UUID, user: CurrentUser, session: DbSession
) -> None:
    try:
        service.remove_member(session, user, org_id, member_id)
    except tuple(ERRORS) as error:
        raise http_error(error) from None
    session.commit()
