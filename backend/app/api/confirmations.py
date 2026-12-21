"""A person confirms a skill (M11.12, D-040, docs/design/assessments.md §8). Members of a
verified employer or university. Students are named by the organization's candidate
code (M14.3). The rules: app/services/confirmations.py.

GET  /organizations/{id}/assessments?skill_id=…           → 200 the skill's assessments
     (`assessments`: [{id, format}]), every approved question with its answer key and
     explanation (en, fr), and the practical task (statement, template repository)
GET  /organizations/{id}/candidates/{code}/attempts?skill_id=… → 200 the student's finished
     self-test attempts (answers chosen and right or wrong, or the repository): only if
     the student agreed, else 403 `attempts_not_shared`
POST /organizations/{id}/candidates/{code}/confirm         → 201 confirmed. Body:
     `{"skill_id", "assessment_id"}`. The skill becomes `assessed` for the student.

Errors: 404 `not_found` (not a member, or no such assessment for that skill), 403
`not_allowed` (not a verified employer or university), 404 `candidate_not_found`,
409 `already_confirmed` (this organization already confirmed this skill).
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from pydantic import BaseModel, ConfigDict, Field

from app.api.current_user import CurrentUser
from app.api.organizations import ERRORS, http_error
from app.config import Settings, get_settings
from app.db.session import DbSession
from app.services import confirmations
from app.services.candidates import CandidateNotFoundError
from app.services.confirmations import AssessmentKit, AttemptView, ConfirmationView

router = APIRouter(prefix="/organizations/{org_id}", tags=["organizations"])

SkillId = Annotated[str, Query(min_length=1, max_length=64)]
STATUS = {
    CandidateNotFoundError: status.HTTP_404_NOT_FOUND,
    confirmations.AttemptsNotSharedError: status.HTTP_403_FORBIDDEN,
    confirmations.AlreadyConfirmedError: status.HTTP_409_CONFLICT,
    confirmations.AssessmentNotFoundError: status.HTTP_404_NOT_FOUND,
}
HANDLED: tuple[type[Exception], ...] = (*ERRORS, *STATUS)


def _error(error: Exception) -> HTTPException:
    if type(error) in STATUS:
        return HTTPException(STATUS[type(error)], detail={"code": getattr(error, "code", "")})
    return http_error(error)


class ConfirmIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    skill_id: str = Field(min_length=1, max_length=64)
    assessment_id: uuid.UUID


@router.get("/assessments")
def assessment_kit(
    org_id: uuid.UUID, skill_id: SkillId, user: CurrentUser, session: DbSession
) -> AssessmentKit:
    try:
        return confirmations.assessment_kit(session, user, org_id, skill_id)
    except HANDLED as error:
        raise _error(error) from None


@router.get("/candidates/{code}/attempts")
def attempts(
    org_id: uuid.UUID,
    code: Annotated[str, Path(max_length=20)],
    skill_id: SkillId,
    user: CurrentUser,
    session: DbSession,
    settings: Annotated[Settings, Depends(get_settings)],
) -> list[AttemptView]:
    try:
        found = confirmations.attempts(
            session, user, org_id, code, skill_id, secret=settings.secret_key
        )
    except HANDLED as error:
        raise _error(error) from None
    session.commit()  # the audit entry
    return found


@router.post("/candidates/{code}/confirm", status_code=status.HTTP_201_CREATED)
def confirm(
    org_id: uuid.UUID,
    code: Annotated[str, Path(max_length=20)],
    body: ConfirmIn,
    user: CurrentUser,
    session: DbSession,
    settings: Annotated[Settings, Depends(get_settings)],
) -> ConfirmationView:
    try:
        view = confirmations.confirm(
            session, user, org_id, code, body.skill_id, body.assessment_id,
            secret=settings.secret_key,
        )  # fmt: skip
    except HANDLED as error:
        raise _error(error) from None
    session.commit()
    return view
