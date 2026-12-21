"""Contact requests, organization side (M14.5, D-025, docs/design/sharing.md §5). Members
of a verified employer. The rules: app/services/contacts.py.

POST /organizations/{id}/candidates/{code}/contact → 201. Body: `{"message",
     "opportunity_id"?}`. 409 `already_requested` (one pending at a time), 429
     `rate_limited` (50 a day), 404 `candidate_not_found`, 404 `posting_not_found` (the
     posting isn't one of the organization's own that students can see)
GET  /organizations/{id}/contacts → 200 every request sent, newest first: `code`,
     `status` (pending / accepted / no_answer: declined, expired, withdrawn and cancelled
     all look the same), `contact` (name, email, github) only while accepted
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, status
from pydantic import BaseModel, ConfigDict, Field

from app.api.current_user import CurrentUser
from app.api.organizations import ERRORS, http_error
from app.config import Settings, get_settings
from app.db.session import DbSession
from app.services import contacts
from app.services.candidates import CandidateNotFoundError, RateLimitedError
from app.services.contacts import SentRequest

router = APIRouter(prefix="/organizations/{org_id}", tags=["organizations"])

STATUS = {
    CandidateNotFoundError: status.HTTP_404_NOT_FOUND,
    RateLimitedError: status.HTTP_429_TOO_MANY_REQUESTS,
    contacts.AlreadyRequestedError: status.HTTP_409_CONFLICT,
    contacts.PostingNotFoundError: status.HTTP_404_NOT_FOUND,
}
HANDLED: tuple[type[Exception], ...] = (*ERRORS, *STATUS)


class ContactIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message: str = Field(min_length=1, max_length=1000)
    opportunity_id: uuid.UUID | None = None


def _error(error: Exception) -> HTTPException:
    if type(error) in STATUS:
        return HTTPException(STATUS[type(error)], detail={"code": getattr(error, "code", "")})
    return http_error(error)


@router.post("/candidates/{code}/contact", status_code=status.HTTP_201_CREATED)
def request_contact(
    org_id: uuid.UUID,
    code: Annotated[str, Path(max_length=20)],
    body: ContactIn,
    user: CurrentUser,
    session: DbSession,
    settings: Annotated[Settings, Depends(get_settings)],
) -> SentRequest:
    try:
        sent = contacts.request_contact(
            session, user, org_id, code, body.message, body.opportunity_id,
            secret=settings.secret_key,
        )  # fmt: skip
    except HANDLED as error:
        raise _error(error) from None
    session.commit()
    return sent


@router.get("/contacts")
def organization_contacts(
    org_id: uuid.UUID,
    user: CurrentUser,
    session: DbSession,
    settings: Annotated[Settings, Depends(get_settings)],
) -> list[SentRequest]:
    try:
        return contacts.organization_contacts(session, user, org_id, secret=settings.secret_key)
    except HANDLED as error:
        raise _error(error) from None
