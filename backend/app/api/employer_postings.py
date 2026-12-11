"""Postings submitted by an employer (M13.3). Roles are checked in
app/services/employer_postings.py; moderation is in app/api/admin.py.

POST /organizations/{id}/postings                → 201 a new `pending` posting (members of
                                                   a verified employer). Body: `title`,
                                                   `kind` (internship / job), `description`,
                                                   `language` (en / fr), optional
                                                   `location`, `url`, `closes_on`
GET  /organizations/{id}/postings                → 200 all its postings, newest first (members)
PATCH /organizations/{id}/postings/{posting_id}  → 200 changed and back to `pending`; only
                                                   the fields given change
POST /organizations/{id}/postings/{posting_id}/withdraw → 200 `withdrawn`: hidden from
                                                   students at once; final

Each posting has `status`: pending / approved / rejected / withdrawn / expired (approved,
but `closes_on` has passed), and `rejection_reason` (a code) when rejected.

Errors (body `{"detail": {"code": ...}}`): 404 `not_found` (not a member), 403
`not_allowed` (the organization isn't a verified employer), 404 `posting_not_found`
(not one of its postings), 409 `posting_withdrawn` (editing a withdrawn posting).
"""

import uuid

from fastapi import APIRouter, status

from app.api.current_user import CurrentUser
from app.api.organizations import ERRORS, http_error
from app.db.session import DbSession
from app.services import employer_postings as service
from app.services.employer_postings import PostingChanges, PostingFields, PostingView

router = APIRouter(prefix="/organizations/{org_id}/postings", tags=["organizations"])


@router.post("", status_code=status.HTTP_201_CREATED)
def submit(
    org_id: uuid.UUID, body: PostingFields, user: CurrentUser, session: DbSession
) -> PostingView:
    try:
        posting = service.submit(session, user, org_id, body)
    except tuple(ERRORS) as error:
        raise http_error(error) from None
    session.commit()
    return posting


@router.get("")
def list_postings(org_id: uuid.UUID, user: CurrentUser, session: DbSession) -> list[PostingView]:
    try:
        return service.list_for_organization(session, user, org_id)
    except tuple(ERRORS) as error:
        raise http_error(error) from None


@router.patch("/{posting_id}")
def edit(
    org_id: uuid.UUID,
    posting_id: uuid.UUID,
    body: PostingChanges,
    user: CurrentUser,
    session: DbSession,
) -> PostingView:
    try:
        posting = service.edit(session, user, org_id, posting_id, body)
    except tuple(ERRORS) as error:
        raise http_error(error) from None
    session.commit()
    return posting


@router.post("/{posting_id}/withdraw")
def withdraw(
    org_id: uuid.UUID, posting_id: uuid.UUID, user: CurrentUser, session: DbSession
) -> PostingView:
    try:
        posting = service.withdraw(session, user, org_id, posting_id)
    except tuple(ERRORS) as error:
        raise http_error(error) from None
    session.commit()
    return posting
