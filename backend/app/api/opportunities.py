"""The curated internship and job postings (M7.1), for any logged-in user.

GET /opportunities       → 200 every posting, newest first (then by title), without its
                           text: `id`, `title`, `organization`, `kind` (internship / job),
                           `location`, `language` (en / fr), `url`, `posted_on`
GET /opportunities/{id}  → 200 the same plus `description`, the full text, never translated,
                           and `requirements` (M7.2): `kind` (skill / experience /
                           qualification), `skill_id`, `importance` (required /
                           nice_to_have), `raw_text` (the posting's words), `min_years`,
                           `produced_by` (rules / multi_agent). Empty until
                           `python -m app.opportunities.extract` has run.

Errors (body `{"detail": {"code": ...}}`):
- 404 `not_found`: no posting with that id

Postings are added only by loading the seed file (app/opportunities/seed.py).
"""

import uuid

from fastapi import APIRouter, HTTPException, status

from app.api.current_user import CurrentUser
from app.db.session import DbSession
from app.services import opportunities
from app.services.opportunities import OpportunityDetail, OpportunitySummary

router = APIRouter(prefix="/opportunities", tags=["opportunities"])


@router.get("")
def list_opportunities(user: CurrentUser, session: DbSession) -> list[OpportunitySummary]:
    return opportunities.list_opportunities(session)


@router.get("/{opportunity_id}")
def get_opportunity(
    opportunity_id: uuid.UUID, user: CurrentUser, session: DbSession
) -> OpportunityDetail:
    try:
        return opportunities.get_opportunity(session, opportunity_id)
    except opportunities.OpportunityNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail={"code": "not_found"}) from None
