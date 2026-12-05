"""Assessments (M11.4, D-020): taking a skill's quiz. Grading happens on the server only.

GET  /assessments?skill_id=python                → 200 the skill's quizzes, with this user's
                                                   attempts used, next allowed time, open
                                                   attempt and last pass
POST /assessments/{assessment_id}/attempts       → 201 a new attempt with its 6 questions,
                                                   or 200 the attempt already open.
                                                   Body: `{"content_language": "en" | "fr"}`
GET  /assessments/attempts/{attempt_id}          → 200 the attempt (questions; after it's
                                                   finished, the result and explanations)
POST /assessments/attempts/{attempt_id}/submit   → 200 the graded attempt.
                                                   Body: `{"answers": [{"question_id", "option"}]}`
                                                   (`option` = 0-based index, or null)

The answer key is never sent: a finished attempt says only whether each chosen option
was right. Times come from the server's clock (`deadline_at`, `server_now`).

Errors (body `{"detail": {"code": ...}}`):
- 404 `not_found`: unknown skill or assessment, or not the caller's attempt
- 409 `assessment_unavailable`: the quiz's question bank is too small to start
- 409 `attempt_too_soon` / `attempt_limit_reached`, with `next_attempt_at`: wait 24 hours
  after a result that isn't a pass; at most 3 attempts in 30 days
- 409 `attempt_finished`: already submitted
- 409 `assessment_expired`: submitted after the time; stored as incomplete (not passed)
- 422 `invalid_answers`: a question not in the attempt, or an option that doesn't exist

How it works: app/services/assessments.py.
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Response, status
from pydantic import BaseModel, ConfigDict, Field

from app.api.current_user import CurrentUser
from app.db.session import DbSession
from app.db.values import ContentLanguage
from app.services import assessments as service
from app.services.assessments import AssessmentSummary, AttemptView

router = APIRouter(prefix="/assessments", tags=["assessments"])


class StartIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    content_language: ContentLanguage


class AnswerIn(BaseModel):
    question_id: uuid.UUID
    option: int | None


class SubmitIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    answers: Annotated[list[AnswerIn], Field(max_length=50)]


def _error(status_code: int, error: service.AssessmentError) -> HTTPException:
    detail: dict[str, object] = {"code": error.code}
    next_at = getattr(error, "next_attempt_at", None)
    if next_at is not None:
        detail["next_attempt_at"] = next_at.isoformat()
    return HTTPException(status_code, detail=detail)


@router.get("")
def list_assessments(
    skill_id: Annotated[str, Query(max_length=64)], user: CurrentUser, session: DbSession
) -> list[AssessmentSummary]:
    try:
        result = service.list_assessments(session, user, skill_id)
    except service.AssessmentNotFoundError as error:
        raise _error(status.HTTP_404_NOT_FOUND, error) from None
    session.commit()  # expired open attempts were just closed
    return result


@router.post("/{assessment_id}/attempts", status_code=status.HTTP_201_CREATED)
def start_attempt(
    assessment_id: uuid.UUID,
    body: StartIn,
    user: CurrentUser,
    session: DbSession,
    response: Response,
) -> AttemptView:
    try:
        view, created = service.start_attempt(session, user, assessment_id, body.content_language)
    except service.AssessmentNotFoundError as error:
        raise _error(status.HTTP_404_NOT_FOUND, error) from None
    except (
        service.AssessmentUnavailableError,
        service.AttemptTooSoonError,
        service.AttemptLimitReachedError,
    ) as error:
        session.commit()  # keep expired attempts closed
        raise _error(status.HTTP_409_CONFLICT, error) from None
    session.commit()
    if not created:
        response.status_code = status.HTTP_200_OK
    return view


@router.get("/attempts/{attempt_id}")
def get_attempt(attempt_id: uuid.UUID, user: CurrentUser, session: DbSession) -> AttemptView:
    try:
        view = service.get_attempt(session, user, attempt_id)
    except service.AssessmentNotFoundError as error:
        raise _error(status.HTTP_404_NOT_FOUND, error) from None
    session.commit()  # closed as incomplete if its time ran out
    return view


@router.post("/attempts/{attempt_id}/submit")
def submit_attempt(
    attempt_id: uuid.UUID, body: SubmitIn, user: CurrentUser, session: DbSession
) -> AttemptView:
    choices = {answer.question_id: answer.option for answer in body.answers}
    try:
        view = service.submit_attempt(session, user, attempt_id, choices)
    except service.AssessmentNotFoundError as error:
        raise _error(status.HTTP_404_NOT_FOUND, error) from None
    except service.AttemptFinishedError as error:
        raise _error(status.HTTP_409_CONFLICT, error) from None
    except service.InvalidAnswersError as error:
        raise _error(status.HTTP_422_UNPROCESSABLE_CONTENT, error) from None
    except service.AssessmentExpiredError as error:
        session.commit()  # the late attempt is stored as incomplete before refusing it
        raise _error(status.HTTP_409_CONFLICT, error) from None
    session.commit()
    return view
