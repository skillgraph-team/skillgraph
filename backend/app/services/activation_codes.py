"""Activation codes (M16.3, D-028): premium without payment in the app.

    codes = create_codes(session, admin, audience="student", days=30, max_uses=20, count=1)
    redeem_for_user(session, user, "SG-7KQ2-M9XD")            # the student becomes premium
    redeem_for_organization(session, user, org_id, "SG-...")  # an org admin, for the org

Creating needs a platform admin (`NotAllowedError`). Redeeming checks, in order: the code
exists (`CodeNotFoundError`; typed case and spaces don't matter), it is still valid
(`valid_until`) and has uses left (`CodeUsedUpError`), it is for this kind of account
(`CodeWrongAudienceError`), and this account hasn't used it before
(`CodeAlreadyRedeemedError`). Then the account is premium for `days` more days, counted
from its current end date if it is still premium, else from now. The limits rise at once:
app/services/plans.py reads the plan on every check. Who redeemed what stays in
`activation_redemptions`. Flushes but never commits.
"""

import secrets
import uuid
from datetime import UTC, datetime, timedelta

from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth.permissions import require_admin, require_platform_admin
from app.db.models import ActivationCode, ActivationRedemption, Organization, User
from app.db.values import CodeAudience
from app.services.plans import PlanUsage, effective_plan, organization_usage, user_usage

ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no 0/O or 1/I, easy to type from paper
MAX_COUNT = 200


class CodeNotFoundError(Exception):
    code = "code_not_found"


class CodeUsedUpError(Exception):
    """No uses left, or past its `valid_until`."""

    code = "code_used_up"


class CodeWrongAudienceError(Exception):
    code = "code_wrong_audience"


class CodeAlreadyRedeemedError(Exception):
    code = "code_already_redeemed"


class CodeView(BaseModel):
    code: str
    audience: CodeAudience
    days: int
    max_uses: int
    valid_until: datetime | None


def new_code() -> str:
    chars = "".join(secrets.choice(ALPHABET) for _ in range(8))
    return f"SG-{chars[:4]}-{chars[4:]}"


def normalize(code: str) -> str:
    return "".join(code.split()).upper()


def create_codes(
    session: Session,
    admin: User,
    *,
    audience: CodeAudience,
    days: int,
    max_uses: int,
    count: int = 1,
    valid_until: datetime | None = None,
) -> list[CodeView]:
    require_platform_admin(admin)
    rows = [
        ActivationCode(
            code=new_code(),
            audience=audience,
            days=days,
            max_uses=max_uses,
            valid_until=valid_until,
            created_by=admin.id,
        )
        for _ in range(count)
    ]
    session.add_all(rows)
    session.flush()
    return [
        CodeView(
            code=r.code, audience=audience, days=days, max_uses=max_uses, valid_until=valid_until
        )
        for r in rows
    ]


def _usable(session: Session, text: str, audience: CodeAudience, now: datetime) -> ActivationCode:
    code = session.scalar(
        select(ActivationCode).where(ActivationCode.code == normalize(text)).with_for_update()
    )
    if code is None:
        raise CodeNotFoundError
    used = session.scalar(select(func.count()).where(ActivationRedemption.code_id == code.id))
    if (code.valid_until is not None and code.valid_until <= now) or (used or 0) >= code.max_uses:
        raise CodeUsedUpError
    if code.audience != audience:
        raise CodeWrongAudienceError
    return code


def _extend(account: User | Organization, days: int, now: datetime) -> None:
    current = account.plan_expires_at
    if effective_plan(account, now) == "premium" and current is None:
        return  # premium with no end, set by hand: a code can't shorten it
    start = current if current is not None and current > now else now
    account.plan, account.plan_expires_at = "premium", start + timedelta(days=days)


def redeem_for_user(
    session: Session, user: User, text: str, *, now: datetime | None = None
) -> PlanUsage:
    now = now or datetime.now(UTC)
    code = _usable(session, text, "student", now)
    done = session.scalar(
        select(ActivationRedemption.id).where(
            ActivationRedemption.code_id == code.id, ActivationRedemption.user_id == user.id
        )
    )
    if done is not None:
        raise CodeAlreadyRedeemedError
    session.add(ActivationRedemption(code_id=code.id, user_id=user.id))
    _extend(user, code.days, now)
    session.flush()
    return user_usage(session, user, now=now)


def redeem_for_organization(
    session: Session, user: User, org_id: uuid.UUID, text: str, *, now: datetime | None = None
) -> PlanUsage:
    require_admin(session, user, org_id)
    org = session.get_one(Organization, org_id)
    now = now or datetime.now(UTC)
    code = _usable(session, text, "organization", now)
    done = session.scalar(
        select(ActivationRedemption.id).where(
            ActivationRedemption.code_id == code.id,
            ActivationRedemption.organization_id == org.id,
        )
    )
    if done is not None:
        raise CodeAlreadyRedeemedError
    session.add(ActivationRedemption(code_id=code.id, organization_id=org.id))
    _extend(org, code.days, now)
    session.flush()
    return organization_usage(session, org, now=now)
