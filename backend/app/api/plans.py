"""Plan and usage (M16.1, D-027). The limits: app/services/plans.py.

GET /account/plan → 200 `{plan, limits: [{limit, used, max, resets_at}]}` for the student.
GET /organizations/{org_id}/plan → 200 the same for the organization (members only;
  404 `not_found` / 403 `not_allowed`). Universities: `limits` is empty (none apply).

Any endpoint over a limit answers 403 `{"code": "plan_limit_reached", "limit", "max",
"used", "resets_at"}` (app/main.py); `resets_at` is null when the limit doesn't reset.
"""

import uuid

from fastapi import APIRouter

from app.api.current_user import CurrentUser
from app.api.organizations import http_error
from app.auth.permissions import NotAllowedError, OrganizationNotFoundError, require_member
from app.db.models import Organization
from app.db.session import DbSession
from app.services.plans import PlanUsage, organization_usage, user_usage

router = APIRouter(tags=["plans"])


@router.get("/account/plan")
def my_plan(user: CurrentUser, session: DbSession) -> PlanUsage:
    return user_usage(session, user)


@router.get("/organizations/{org_id}/plan")
def organization_plan(org_id: uuid.UUID, user: CurrentUser, session: DbSession) -> PlanUsage:
    try:
        require_member(session, user, org_id)
    except (OrganizationNotFoundError, NotAllowedError) as error:
        raise http_error(error) from None
    return organization_usage(session, session.get_one(Organization, org_id))
