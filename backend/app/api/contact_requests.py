"""Contact requests, student side (M14.5, docs/design/sharing.md §5).

GET  /profile/contact-requests                 → 200 requests received, newest first:
     `organization`, `message`, `posting`, `status` (pending / accepted / declined /
     withdrawn / cancelled / expired), `share_github`, `created_at`, `expires_at`
POST /profile/contact-requests/{id}/accept     → 204. Body: `{"share_github"?: false}`:
     the organization then sees your name and email (and GitHub only if ticked)
POST /profile/contact-requests/{id}/decline    → 204: the organization sees "no answer"
POST /profile/contact-requests/{id}/withdraw   → 204: an accepted contact; it stops
     seeing your details
Errors: 404 `not_found`, 409 `not_pending` (already answered or expired).
"""

import uuid

from fastapi import APIRouter, HTTPException, Response, status
from pydantic import BaseModel, ConfigDict

from app.api.current_user import CurrentUser
from app.db.session import DbSession
from app.services import contacts
from app.services.contacts import IncomingRequest

router = APIRouter(prefix="/profile/contact-requests", tags=["profile"])

STATUS = {
    contacts.RequestNotFoundError: status.HTTP_404_NOT_FOUND,
    contacts.NotPendingError: status.HTTP_409_CONFLICT,
}


class AcceptIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    share_github: bool = False


class EmptyIn(BaseModel):
    model_config = ConfigDict(extra="forbid")


def _done(session: DbSession) -> Response:
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def _error(error: Exception) -> HTTPException:
    return HTTPException(STATUS[type(error)], detail={"code": getattr(error, "code", "")})


@router.get("")
def my_requests(user: CurrentUser, session: DbSession) -> list[IncomingRequest]:
    return contacts.my_requests(session, user)


@router.post("/{request_id}/accept", status_code=status.HTTP_204_NO_CONTENT)
def accept(
    request_id: uuid.UUID, body: AcceptIn, user: CurrentUser, session: DbSession
) -> Response:
    try:
        contacts.accept(session, user, request_id, share_github=body.share_github)
    except tuple(STATUS) as error:
        raise _error(error) from None
    return _done(session)


@router.post("/{request_id}/decline", status_code=status.HTTP_204_NO_CONTENT)
def decline(
    request_id: uuid.UUID, body: EmptyIn, user: CurrentUser, session: DbSession
) -> Response:
    try:
        contacts.decline(session, user, request_id)
    except tuple(STATUS) as error:
        raise _error(error) from None
    return _done(session)


@router.post("/{request_id}/withdraw", status_code=status.HTTP_204_NO_CONTENT)
def withdraw(
    request_id: uuid.UUID, body: EmptyIn, user: CurrentUser, session: DbSession
) -> Response:
    try:
        contacts.withdraw(session, user, request_id)
    except tuple(STATUS) as error:
        raise _error(error) from None
    return _done(session)
