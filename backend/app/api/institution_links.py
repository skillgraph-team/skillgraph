"""A student's links to institutions (M15.2, D-026, docs/design/institutions.md).

GET    /profile/institutions        → 200 the student's links: `id`, `institution`,
                                      `cohort`, `consented_at`
POST   /profile/institutions        → 201 linked. Body: `{"code", "consent"}`; consent must
                                      be true (after the text `institution.link_consent`)
DELETE /profile/institutions/{id}   → 204 unlinked at once

Errors: 422 `institution_consent_required`; 404 `code_not_found` (unknown or closed
code, or the institution isn't verified); 409 `already_linked`; 404 `not_found`.
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, HTTPException, Response, status
from pydantic import BaseModel, ConfigDict, StringConstraints

from app.api.current_user import CurrentUser
from app.db.session import DbSession
from app.services import institutions
from app.services.institutions import LinkView

router = APIRouter(prefix="/profile/institutions", tags=["profile"])

STATUS = {
    institutions.ConsentRequiredError: status.HTTP_422_UNPROCESSABLE_CONTENT,
    institutions.CodeNotFoundError: status.HTTP_404_NOT_FOUND,
    institutions.AlreadyLinkedError: status.HTTP_409_CONFLICT,
    institutions.LinkNotFoundError: status.HTTP_404_NOT_FOUND,
}


class LinkIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20)]
    consent: bool = False


def _error(error: Exception) -> HTTPException:
    return HTTPException(STATUS[type(error)], detail={"code": getattr(error, "code", "unknown")})


@router.get("")
def my_links(user: CurrentUser, session: DbSession) -> list[LinkView]:
    return institutions.my_links(session, user)


@router.post("", status_code=status.HTTP_201_CREATED)
def link(body: LinkIn, user: CurrentUser, session: DbSession) -> LinkView:
    try:
        view = institutions.link(session, user, body.code, consent=body.consent)
    except tuple(STATUS) as error:
        raise _error(error) from None
    session.commit()
    return view


@router.delete("/{link_id}", status_code=status.HTTP_204_NO_CONTENT)
def unlink(link_id: uuid.UUID, user: CurrentUser, session: DbSession) -> Response:
    try:
        institutions.unlink(session, user, link_id)
    except tuple(STATUS) as error:
        raise _error(error) from None
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
