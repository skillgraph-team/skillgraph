"""Figures about an institution's linked students (M15.3, D-026,
docs/design/institutions.md §3–§4). Members of a verified university or training center.

GET /organizations/{id}/analytics?cohort_id=…&posting_id=…&posting_id=…
    → 200 `{cohort_id, students, withheld, skills, gaps}`. Without `cohort_id`: the whole
      institution. `skills`: [{skill_id, names, total, claimed, demonstrated, assessed}],
      most held first (≤ 50). `gaps`, one per `posting_id` (≤ 5, postings students can
      see): [{posting_id, title, skills: [{skill_id, names, importance, matched,
      to_strengthen, missing}]}]. Every count under 10, and any count that would reveal
      one, is null; below 10 students `withheld` is true and there are no figures.

POST /organizations/{id}/analytics/training → 200 `{withheld, students, suggestions,
      explained_by}` (M15.4). Body: `{"cohort_id"?, "posting_ids": [1–5], "language"}`.
      The Training Agent's prioritized suggestions from the protected gaps only, each
      with `figures` (missing, to_strengthen, postings_asking), `why` citing them,
      `resources` from SkillGraph's list and `written_by` (agent / rules).

Errors: 404 `not_found` (not a member, not its cohort, or a posting students can't
see), 403 `not_allowed` (not a verified university or training center).
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, Field

from app.api.current_user import CurrentUser
from app.api.organizations import ERRORS, http_error
from app.config import get_settings
from app.db.session import DbSession
from app.db.values import Language
from app.llm.factory import build_provider
from app.llm.types import Provider
from app.services import cohort_analytics, cohort_training
from app.services.cohort_analytics import Analytics
from app.services.cohort_training import TrainingResult
from app.services.institutions import LinkNotFoundError
from app.services.matches import NoRequirementsError
from app.services.opportunities import OpportunityNotFoundError

router = APIRouter(prefix="/organizations/{org_id}/analytics", tags=["organizations"])

HANDLED: tuple[type[Exception], ...] = (
    *ERRORS,
    LinkNotFoundError,
    OpportunityNotFoundError,
    NoRequirementsError,
)


@router.get("")
def analytics(
    org_id: uuid.UUID,
    user: CurrentUser,
    session: DbSession,
    cohort_id: uuid.UUID | None = None,
    posting_id: Annotated[list[uuid.UUID] | None, Query(max_length=5)] = None,
) -> Analytics:
    try:
        result = cohort_analytics.analytics(session, user, org_id, cohort_id, posting_id or [])
    except HANDLED as error:
        if isinstance(error, (LinkNotFoundError, OpportunityNotFoundError)):
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail={"code": "not_found"}) from None
        if isinstance(error, NoRequirementsError):
            raise HTTPException(status.HTTP_409_CONFLICT, detail={"code": error.code}) from None
        raise http_error(error) from None
    session.commit()  # the audit entry
    return result


class TrainingIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cohort_id: uuid.UUID | None = None
    posting_ids: list[uuid.UUID] = Field(min_length=1, max_length=5)
    language: Language = "en"


def get_training_provider() -> Provider:
    """The LLM for training suggestions; tests replace it with a scripted one."""
    return build_provider(get_settings())


@router.post("/training")
def training(
    org_id: uuid.UUID,
    body: TrainingIn,
    user: CurrentUser,
    session: DbSession,
    provider: Annotated[Provider, Depends(get_training_provider)],
) -> TrainingResult:
    try:
        result = cohort_training.suggest(
            session, user, org_id, body.cohort_id, body.posting_ids,
            language=body.language, provider=provider,
        )  # fmt: skip
    except HANDLED as error:
        if isinstance(error, (LinkNotFoundError, OpportunityNotFoundError)):
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail={"code": "not_found"}) from None
        if isinstance(error, NoRequirementsError):
            raise HTTPException(status.HTTP_409_CONFLICT, detail={"code": error.code}) from None
        raise http_error(error) from None
    session.commit()  # the audit entry
    return result
