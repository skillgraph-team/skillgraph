"""Plan, usage and upgrades (M16.1, M16.3; D-027, D-028). Services: app/services/plans.py,
app/services/activation_codes.py.

GET  /account/plan → 200 `{plan, plan_expires_at, limits: [{limit, used, max, resets_at}]}`
POST /account/plan/redeem {"code"} → 200 the same, now premium (a student code)
GET  /organizations/{org_id}/plan → 200 the same for the organization (members only)
POST /organizations/{org_id}/plan/redeem {"code"} → 200 (the organization's admins only)
POST /admin/activation-codes {"audience", "days", "max_uses", "count"?, "valid_until"?}
  → 201 the new codes (platform admins only)

Redeeming: 404 `code_not_found`, 409 `code_used_up` (no uses left or past its date) /
`code_already_redeemed` (this account used it), 422 `code_wrong_audience` (a student code
for an organization or the other way). Organizations: 404 `not_found` / 403 `not_allowed`.
Universities' `limits` is empty (none apply). Any endpoint over a limit answers 403
`plan_limit_reached` with `limit`, `max`, `used`, `resets_at` (app/main.py).
"""

import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field

from app.api.current_user import CurrentUser
from app.api.organizations import http_error
from app.auth.permissions import NotAllowedError, OrganizationNotFoundError, require_member
from app.db.models import Organization
from app.db.session import DbSession
from app.db.values import CodeAudience
from app.services import activation_codes as codes
from app.services.plans import PlanUsage, organization_usage, user_usage

router = APIRouter(tags=["plans"])

CODE_ERRORS: dict[type[Exception], int] = {
    codes.CodeNotFoundError: status.HTTP_404_NOT_FOUND,
    codes.CodeUsedUpError: status.HTTP_409_CONFLICT,
    codes.CodeAlreadyRedeemedError: status.HTTP_409_CONFLICT,
    codes.CodeWrongAudienceError: status.HTTP_422_UNPROCESSABLE_CONTENT,
}
ORG_ERRORS = (OrganizationNotFoundError, NotAllowedError)


class RedeemIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: Annotated[str, Field(min_length=1, max_length=40)]


class CreateCodesIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    audience: CodeAudience
    days: Annotated[int, Field(ge=1, le=366)]
    max_uses: Annotated[int, Field(ge=1, le=10_000)]
    count: Annotated[int, Field(ge=1, le=codes.MAX_COUNT)] = 1
    valid_until: datetime | None = None


def _code_error(error: Exception) -> HTTPException:
    return HTTPException(CODE_ERRORS[type(error)], detail={"code": getattr(error, "code", "")})


@router.get("/account/plan")
def my_plan(user: CurrentUser, session: DbSession) -> PlanUsage:
    return user_usage(session, user)


@router.post("/account/plan/redeem")
def redeem_mine(body: RedeemIn, user: CurrentUser, session: DbSession) -> PlanUsage:
    try:
        usage = codes.redeem_for_user(session, user, body.code)
    except tuple(CODE_ERRORS) as error:
        raise _code_error(error) from None
    session.commit()
    return usage


@router.get("/organizations/{org_id}/plan")
def organization_plan(org_id: uuid.UUID, user: CurrentUser, session: DbSession) -> PlanUsage:
    try:
        require_member(session, user, org_id)
    except ORG_ERRORS as error:
        raise http_error(error) from None
    return organization_usage(session, session.get_one(Organization, org_id))


@router.post("/organizations/{org_id}/plan/redeem")
def redeem_for_organization(
    org_id: uuid.UUID, body: RedeemIn, user: CurrentUser, session: DbSession
) -> PlanUsage:
    try:
        usage = codes.redeem_for_organization(session, user, org_id, body.code)
    except ORG_ERRORS as error:
        raise http_error(error) from None
    except tuple(CODE_ERRORS) as error:
        raise _code_error(error) from None
    session.commit()
    return usage


@router.post("/admin/activation-codes", status_code=status.HTTP_201_CREATED)
def create_codes(
    body: CreateCodesIn, user: CurrentUser, session: DbSession
) -> list[codes.CodeView]:
    try:
        created = codes.create_codes(session, user, **body.model_dump())
    except NotAllowedError as error:
        raise http_error(error) from None
    session.commit()
    return created
