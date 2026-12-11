"""An institution's cohorts and invite codes (M15.2, D-026, docs/design/institutions.md).
Members of a verified university or training center only.

POST /organizations/{id}/cohorts                    → 201 a cohort. Body: `{"name"}`
GET  /organizations/{id}/cohorts                    → 200 its cohorts, newest first
POST /organizations/{id}/cohorts/{cohort_id}/close  → 200 closed to new links

Each cohort: `id`, `name`, `code` (the invite code students enter), `closed`,
`created_at`, `linked` (linked students, or null when fewer than 10).
Errors: 404 `not_found` (not a member, or not its cohort), 403 `not_allowed` (not a
verified university or training center).
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, ConfigDict, StringConstraints

from app.api.current_user import CurrentUser
from app.api.organizations import ERRORS, http_error
from app.db.session import DbSession
from app.services import institutions
from app.services.institutions import CohortView

router = APIRouter(prefix="/organizations/{org_id}/cohorts", tags=["organizations"])


class CohortIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


def _error(error: Exception) -> HTTPException:
    if isinstance(error, institutions.LinkNotFoundError):
        return HTTPException(status.HTTP_404_NOT_FOUND, detail={"code": error.code})
    return http_error(error)


HANDLED: tuple[type[Exception], ...] = (*ERRORS, institutions.LinkNotFoundError)


@router.post("", status_code=status.HTTP_201_CREATED)
def create(org_id: uuid.UUID, body: CohortIn, user: CurrentUser, session: DbSession) -> CohortView:
    try:
        cohort = institutions.create_cohort(session, user, org_id, body.name)
    except HANDLED as error:
        raise _error(error) from None
    session.commit()
    return cohort


@router.get("")
def list_cohorts(org_id: uuid.UUID, user: CurrentUser, session: DbSession) -> list[CohortView]:
    try:
        return institutions.list_cohorts(session, user, org_id)
    except HANDLED as error:
        raise _error(error) from None


@router.post("/{cohort_id}/close")
def close(
    org_id: uuid.UUID, cohort_id: uuid.UUID, user: CurrentUser, session: DbSession
) -> CohortView:
    try:
        cohort = institutions.close_cohort(session, user, org_id, cohort_id)
    except HANDLED as error:
        raise _error(error) from None
    session.commit()
    return cohort
