"""Assessments (M11.4, M11.6, D-020, D-040): a skill's quiz and practical task, taken alone
as practice. Grading happens on the server (quiz) or on GitHub (practical task, D-021).

GET  /assessments?skill_id=python                → 200 the skill's quiz and/or practical
                                                   task (`format`), with this user's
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
POST /assessments/attempts/{attempt_id}/check    → 200 a practical task attempt after
                                                   reading the student's repo: `task.
                                                   last_check` (waiting / checking /
                                                   passed / failed + reason); finished
                                                   when passed. Body: `{"repo": "owner/name"}`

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
- 409 `wrong_assessment_format`: answers sent to a practical task, or a repo to a quiz
- 409 `github_consent_required`: no GitHub username on the profile, or no consent (M3.9)
- 429 `github_rate_limited` (with `reset_at`) / 502 `github_unavailable`: GitHub's side

How it works: app/services/assessments.py.
"""

import uuid
from collections.abc import Iterator
from typing import Annotated

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pydantic import BaseModel, ConfigDict, Field

from app.api.current_user import CurrentUser
from app.config import Settings, get_settings
from app.db.session import DbSession
from app.db.values import ContentLanguage
from app.ingestion.github_client import GitHubClient, GitHubRateLimitError, GitHubUnavailableError
from app.services import assessments as service
from app.services import practical_tasks
from app.services.assessments import AssessmentSummary, AttemptView

router = APIRouter(prefix="/assessments", tags=["assessments"])


class StartIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    content_language: ContentLanguage


class AnswerIn(BaseModel):
    question_id: uuid.UUID
    option: int | None


class CheckIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    repo: Annotated[str, Field(pattern=r"^[A-Za-z0-9-]{1,39}/[A-Za-z0-9._-]{1,100}$")]
    """The student's repo, `owner/name`, created from the task's template."""


def get_check_github_client(
    settings: Annotated[Settings, Depends(get_settings)],
) -> Iterator[GitHubClient]:
    """Like the import's client, but never answers from the cache without asking GitHub
    (cache_seconds=0): a run's status changes from minute to minute. Unchanged answers
    still come back as free 304s (ETag). Tests replace it with saved answers."""
    token = settings.github_token.get_secret_value() if settings.github_token else None
    with httpx.Client(
        base_url=settings.github_api_url, headers={"User-Agent": "skillgraph"}
    ) as http:
        yield GitHubClient(http, cache_dir=settings.github_cache_dir, cache_seconds=0, token=token)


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
    except (service.AttemptFinishedError, service.WrongFormatError) as error:
        raise _error(status.HTTP_409_CONFLICT, error) from None
    except service.InvalidAnswersError as error:
        raise _error(status.HTTP_422_UNPROCESSABLE_CONTENT, error) from None
    except service.AssessmentExpiredError as error:
        session.commit()  # the late attempt is stored as incomplete before refusing it
        raise _error(status.HTTP_409_CONFLICT, error) from None
    session.commit()
    return view


@router.post("/attempts/{attempt_id}/check")
def check_attempt(
    attempt_id: uuid.UUID,
    body: CheckIn,
    user: CurrentUser,
    session: DbSession,
    github: Annotated[GitHubClient, Depends(get_check_github_client)],
) -> AttemptView:
    try:
        view = practical_tasks.check_attempt(session, user, attempt_id, body.repo, github)
    except service.AssessmentNotFoundError as error:
        raise _error(status.HTTP_404_NOT_FOUND, error) from None
    except (
        service.AttemptFinishedError,
        service.WrongFormatError,
        service.AssessmentUnavailableError,
        practical_tasks.GitHubAccountRequiredError,
    ) as error:
        raise _error(status.HTTP_409_CONFLICT, error) from None
    except GitHubRateLimitError as error:
        reset_at = error.reset_at.isoformat() if error.reset_at else None
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            detail={"code": "github_rate_limited", "reset_at": reset_at},
        ) from None
    except GitHubUnavailableError:
        raise HTTPException(
            status.HTTP_502_BAD_GATEWAY, detail={"code": "github_unavailable"}
        ) from None
    session.commit()
    return view
