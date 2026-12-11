"""Figures about an institution's linked students (M15.3, D-026,
docs/design/institutions.md §3–§4). Members of a verified university or training center.

GET /organizations/{id}/analytics?cohort_id=…&posting_id=…&posting_id=…
    → 200 `{cohort_id, students, withheld, skills, gaps}`. Without `cohort_id`: the whole
      institution. `skills`: [{skill_id, names, total, claimed, demonstrated, assessed}],
      most held first (≤ 50). `gaps`, one per `posting_id` (≤ 5, postings students can
      see): [{posting_id, title, skills: [{skill_id, names, importance, matched,
      to_strengthen, missing}]}]. Every count under 10, and any count that would reveal
      one, is null; below 10 students `withheld` is true and there are no figures.

Errors: 404 `not_found` (not a member, not its cohort, or a posting students can't
see), 403 `not_allowed` (not a verified university or training center).
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status

from app.api.current_user import CurrentUser
from app.api.organizations import ERRORS, http_error
from app.db.session import DbSession
from app.services import cohort_analytics
from app.services.cohort_analytics import Analytics
from app.services.institutions import LinkNotFoundError
from app.services.opportunities import OpportunityNotFoundError

router = APIRouter(prefix="/organizations/{org_id}/analytics", tags=["organizations"])

HANDLED: tuple[type[Exception], ...] = (*ERRORS, LinkNotFoundError, OpportunityNotFoundError)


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
        raise http_error(error) from None
    session.commit()  # the audit entry
    return result
