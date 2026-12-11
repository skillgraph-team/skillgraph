"""Candidate search for employers (M14.3, D-025, docs/design/sharing.md). The rules and the
ranking are in app/services/candidates.py.

GET /organizations/{id}/candidates?skill=python&skill=sql&min_status=claimed&min_confidence=low
    → 200 pseudonymous candidate cards, best first (at most 50): `code`, `level`,
      `studies` [{degree, field_of_study}], `skills` [{skill_id, names, status,
      confidence, evidence [{kind, month, reason_code}]}]. `skill` at least once (≤ 10).
GET /organizations/{id}/candidates/{code} → 200 one card.

Only members of a verified employer. Every search, listed candidate and opened card is in
the audit log. Errors (body `{"detail": {"code": ...}}`): 404 `not_found` (not a
member), 403 `not_allowed` (not a verified employer), 404 `candidate_not_found` (the
code is unknown, or the student stopped sharing), 429 `rate_limited`.
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, status

from app.api.current_user import CurrentUser
from app.api.organizations import ERRORS, http_error
from app.config import Settings, get_settings
from app.db.session import DbSession
from app.db.values import Confidence, Status
from app.services import candidates
from app.services.candidates import CandidateCard, CandidateQuery

router = APIRouter(prefix="/organizations/{org_id}/candidates", tags=["organizations"])

SkillId = Annotated[str, Query(min_length=1, max_length=64)]


def _error(error: Exception) -> HTTPException:
    if isinstance(error, candidates.CandidateNotFoundError):
        return HTTPException(status.HTTP_404_NOT_FOUND, detail={"code": error.code})
    if isinstance(error, candidates.RateLimitedError):
        return HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, detail={"code": error.code})
    return http_error(error)


HANDLED: tuple[type[Exception], ...] = (
    *ERRORS,
    candidates.CandidateNotFoundError,
    candidates.RateLimitedError,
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
