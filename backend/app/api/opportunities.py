"""The curated internship and job postings (M7.1), for any logged-in user.

GET /opportunities       → 200 every posting, newest first (then by title), without its
                           text: `id`, `title`, `organization`, `kind` (internship / job),
                           `location`, `language` (en / fr), `url`, `posted_on`
GET /opportunities/search → 200 `{items, total, page, page_size}`: postings matching every
                           given filter, newest first. Query: `q` (words, accents and
                           case ignored; skill names count in en / fr / ar), `skill` (or
                           a skill below it), `location`, `work_mode` (remote / hybrid /
                           on_site), `kind`, `language`, `category` (the caller's match),
                           `page` (from 1), `page_size` (1-50, default 20). Each item adds
                           `work_mode` and the caller's `category` (M13.6)
GET /opportunities/{id}  → 200 the same plus `description`, the full text, never translated,
                           and `requirements` (M7.2): `kind` (skill / experience /
                           qualification), `skill_id`, `importance` (required /
                           nice_to_have), `raw_text` (the posting's words), `min_years`,
                           `produced_by` (rules / multi_agent). Empty until
                           `python -m app.opportunities.extract` has run.

Errors (body `{"detail": {"code": ...}}`):
- 404 `not_found`: no posting with that id

Only visible postings are shown (approved and open, M13.3): curated ones from the seed file
(app/opportunities/seed.py), and employer postings a platform admin approved.
"""

import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query, status

from app.api.current_user import CurrentUser
from app.db.session import DbSession
from app.services import opportunities
from app.services.opportunities import OpportunityDetail, OpportunitySummary
from app.services.opportunity_search import (
    SearchFilters,
    SearchResult,
    WorkMode,
    search_opportunities,
)

router = APIRouter(prefix="/opportunities", tags=["opportunities"])


@router.get("")
def list_opportunities(user: CurrentUser, session: DbSession) -> list[OpportunitySummary]:
    return opportunities.list_opportunities(session)


@router.get("/search")
def search(
    user: CurrentUser,
    session: DbSession,
    q: Annotated[str | None, Query(max_length=200)] = None,
    skill: Annotated[str | None, Query(max_length=64)] = None,
    location: Annotated[str | None, Query(max_length=100)] = None,
    work_mode: WorkMode | None = None,
    kind: Literal["internship", "job"] | None = None,
    language: Literal["en", "fr", "ar", "other"] | None = None,
    category: Literal["strong", "partial", "weak"] | None = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=50)] = 20,
) -> SearchResult:
    filters = SearchFilters(
        q=q,
        skill=skill,
        location=location,
        work_mode=work_mode,
        kind=kind,
        language=language,
        category=category,
    )
    return search_opportunities(session, user, filters, page=page, page_size=page_size)


@router.get("/{opportunity_id}")
def get_opportunity(
    opportunity_id: uuid.UUID, user: CurrentUser, session: DbSession
) -> OpportunityDetail:
    try:
        return opportunities.get_opportunity(session, opportunity_id)
    except opportunities.OpportunityNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail={"code": "not_found"}) from None
