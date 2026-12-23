"""Candidate search for employers (M14.3, D-025, docs/design/sharing.md). The rules and the
ranking are in app/services/candidates.py.

GET /organizations/{id}/candidates?skill=python&skill=sql&min_status=claimed&min_confidence=low
    → 200 pseudonymous candidate cards, best first (at most 50): `code`, `level`,
      `studies` [{degree, field_of_study}], `skills` [{skill_id, names, status,
      confidence, self_described, evidence [{kind, month, reason_code}]}]. `skill` at least
      once (≤ 10). `self_described`: only the candidate's own words support the skill; null
      when the candidate hasn't agreed to share that (D-051). It never filters or ranks.
GET /organizations/{id}/candidates/{code} → 200 one card.
POST /organizations/{id}/candidates/compare → 200 2–5 candidates against one posting
    (M14.4). Body: `{"posting_id", "codes": [...], "language"}`. Each candidate gets the
    Matching Agent's explanation (or the rules' codes when it failed or broke a guardrail:
    `guardrails` says which) and a summary of matched, covered, to-strengthen and missing skills,
    each with its `status` and `self_described` (null when missing). Never a verdict. Runs up to 5
    LLM calls: can take a minute.

Only members of a verified employer. Every search, listed candidate and opened card is in
the audit log. Errors (body `{"detail": {"code": ...}}`): 404 `not_found` (not a
member), 403 `not_allowed` (not a verified employer), 404 `candidate_not_found` (the
code is unknown, or the student stopped sharing), 404 `not_found` also for a posting
students can't see, 429 `rate_limited`, 422 for 1 or more than 5 codes, or the same code
twice.
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.api.current_user import CurrentUser
from app.api.organizations import ERRORS, http_error
from app.config import Settings, get_settings
from app.db.session import DbSession
from app.db.values import Confidence, Language, Status
from app.llm.factory import build_provider
from app.llm.types import Provider
from app.services import candidate_comparison, candidates
from app.services.candidate_comparison import Comparison
from app.services.candidates import CandidateCard, CandidateQuery
from app.services.matches import NoRequirementsError
from app.services.opportunities import OpportunityNotFoundError

router = APIRouter(prefix="/organizations/{org_id}/candidates", tags=["organizations"])


class CompareIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    posting_id: uuid.UUID
    codes: Annotated[list[Annotated[str, Field(max_length=20)]], Field(min_length=2, max_length=5)]
    language: Language = "en"

    @field_validator("codes")
    @classmethod
    def _distinct(cls, codes: list[str]) -> list[str]:
        if len(set(codes)) != len(codes):
            raise ValueError("each candidate once")
        return codes


def get_comparison_provider() -> Provider:
    """The LLM for comparisons; tests replace it with a scripted one."""
    return build_provider(get_settings())


def _error(error: Exception) -> HTTPException:
    if isinstance(error, candidates.CandidateNotFoundError):
        return HTTPException(status.HTTP_404_NOT_FOUND, detail={"code": error.code})
    if isinstance(error, OpportunityNotFoundError):
        return HTTPException(status.HTTP_404_NOT_FOUND, detail={"code": "not_found"})
    if isinstance(error, NoRequirementsError):
        return HTTPException(status.HTTP_409_CONFLICT, detail={"code": error.code})
    if isinstance(error, candidates.RateLimitedError):
        return HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, detail={"code": error.code})
    return http_error(error)


HANDLED: tuple[type[Exception], ...] = (
    *ERRORS,
    candidates.CandidateNotFoundError,
    candidates.RateLimitedError,
    OpportunityNotFoundError,
    NoRequirementsError,
)


@router.get("")
def search(
    org_id: uuid.UUID,
    user: CurrentUser,
    session: DbSession,
    settings: Annotated[Settings, Depends(get_settings)],
    skill: Annotated[list[str], Query(min_length=1, max_length=10)],
    min_status: Status = "claimed",
    min_confidence: Confidence = "low",
) -> list[CandidateCard]:
    query = CandidateQuery(skills=skill, min_status=min_status, min_confidence=min_confidence)
    try:
        cards = candidates.search(session, user, org_id, query, secret=settings.secret_key)
    except HANDLED as error:
        raise _error(error) from None
    session.commit()
    return cards


@router.post("/compare")
def compare(
    org_id: uuid.UUID,
    body: CompareIn,
    user: CurrentUser,
    session: DbSession,
    settings: Annotated[Settings, Depends(get_settings)],
    provider: Annotated[Provider, Depends(get_comparison_provider)],
) -> Comparison:
    try:
        result = candidate_comparison.compare(
            session, user, org_id, body.posting_id, body.codes,
            language=body.language, provider=provider, secret=settings.secret_key,
        )  # fmt: skip
    except HANDLED as error:
        raise _error(error) from None
    session.commit()
    return result


@router.get("/{code}")
def card(
    org_id: uuid.UUID,
    code: Annotated[str, Path(max_length=20)],
    user: CurrentUser,
    session: DbSession,
    settings: Annotated[Settings, Depends(get_settings)],
) -> CandidateCard:
    try:
        found = candidates.card(session, user, org_id, code, secret=settings.secret_key)
    except HANDLED as error:
        raise _error(error) from None
    session.commit()
    return found
