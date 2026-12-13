"""Plans and usage limits (M16.1, D-027): the one place limits are defined and checked.

    plans.check_user(session, user, "agent_runs_per_week")   # raises PlanLimitReachedError
    plans.check_organization(session, org, "active_postings")
    plans.user_usage(session, user)                           # for the plan screen

| Limit | Counts | free | premium |
|---|---|---|---|
| `agent_runs_per_week` (students) | AI agent runs started this week, except failed ones | 3 | 30 |
| `documents` (students) | uploaded CVs, LinkedIn exports and certificates kept | 5 | 50 |
| `active_postings` (employers) | postings pending or approved | 2 | 25 |
| `contact_requests_per_week` (employers) | contact requests sent this week | 10 | 100 |

A week starts on Monday 00:00 UTC; weekly limits reset then (`resets_at`). `documents` and
`active_postings` never reset: deleting a document or withdrawing a posting frees a place.
University organizations have no limits (pilot partners, D-027). The rules (no agent) parts
are never limited: a free student can always rebuild with the rules, match and self-test.
The weekly re-sync's agent runs (M12.6) are never refused (the job has its own weekly cap),
but they do count in the student's week, like any run of theirs.

`PlanLimitReachedError` carries `limit`, `max`, `used` and `resets_at` (null when it never
resets); app/main.py turns it into 403 `plan_limit_reached` with those fields.
"""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Literal

from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import AgentRun, AuditEntry, Opportunity, Organization, Source, User
from app.db.values import Plan

UserLimit = Literal["agent_runs_per_week", "documents"]
OrganizationLimit = Literal["active_postings", "contact_requests_per_week"]
LIMITS: dict[str, dict[str, int]] = {
    "agent_runs_per_week": {"free": 3, "premium": 30},
    "documents": {"free": 5, "premium": 50},
    "active_postings": {"free": 2, "premium": 25},
    "contact_requests_per_week": {"free": 10, "premium": 100},
}
WEEKLY = {"agent_runs_per_week", "contact_requests_per_week"}
DOCUMENT_KINDS = ("cv", "linkedin_pdf", "certificate")
ACTIVE_POSTING = ("pending", "approved")
AGENT_RUN_WORKFLOWS = ("build_profile", "find_internships")


class PlanLimitReachedError(Exception):
    code = "plan_limit_reached"

    def __init__(self, limit: str, maximum: int, used: int, resets_at: datetime | None) -> None:
        super().__init__(limit)
        self.limit, self.max, self.used, self.resets_at = limit, maximum, used, resets_at


def week_start(now: datetime | None = None) -> datetime:
    """Monday 00:00 UTC of the current week."""
    now = (now or datetime.now(UTC)).astimezone(UTC)
    monday = now - timedelta(days=now.weekday())
    return monday.replace(hour=0, minute=0, second=0, microsecond=0)


def _resets_at(limit: str, now: datetime | None) -> datetime | None:
    return week_start(now) + timedelta(days=7) if limit in WEEKLY else None


def _user_used(session: Session, user: User, limit: str, now: datetime | None) -> int:
    if limit == "agent_runs_per_week":
        query = select(func.count()).where(
            AgentRun.user_id == user.id,
            AgentRun.workflow.in_(AGENT_RUN_WORKFLOWS),
            AgentRun.status != "failed",
            AgentRun.started_at >= week_start(now),
        )
    else:
        query = select(func.count()).where(
            Source.user_id == user.id, Source.kind.in_(DOCUMENT_KINDS)
        )
    return session.scalar(query) or 0


def _organization_used(
    session: Session, org: Organization, limit: str, now: datetime | None
) -> int:
    if limit == "active_postings":
        query = select(func.count()).where(
            Opportunity.organization_id == org.id, Opportunity.status.in_(ACTIVE_POSTING)
        )
    else:
        query = select(func.count()).where(
            AuditEntry.organization_id == org.id,
            AuditEntry.action == "contact_requested",
            AuditEntry.created_at >= week_start(now),
        )
    return session.scalar(query) or 0


def effective_plan(account: User | Organization, now: datetime | None = None) -> str:
    """The plan that applies now: premium from an activation code ends at `plan_expires_at`
    (M16.3, D-028); premium with no end date (set by hand) doesn't end."""
    expires = account.plan_expires_at
    if account.plan == "premium" and expires is not None and expires <= (now or datetime.now(UTC)):
        return "free"
    return account.plan


def _check(limit: str, plan: str, used: int, now: datetime | None) -> None:
    maximum = LIMITS[limit][plan]
    if used >= maximum:
        raise PlanLimitReachedError(limit, maximum, used, _resets_at(limit, now))


def check_user(
    session: Session, user: User, limit: UserLimit, *, now: datetime | None = None
) -> None:
    """Raise `PlanLimitReachedError` if one more would go over the user's plan."""
    _check(limit, effective_plan(user, now), _user_used(session, user, limit, now), now)


def check_organization(
    session: Session, org: Organization, limit: OrganizationLimit, *, now: datetime | None = None
) -> None:
    if org.kind == "university":
        return
    _check(limit, effective_plan(org, now), _organization_used(session, org, limit, now), now)


# --- reading -------------------------------------------------------------------------------


class LimitUsage(BaseModel):
    limit: str
    used: int
    max: int
    resets_at: datetime | None


class PlanUsage(BaseModel):
    plan: Plan
    plan_expires_at: datetime | None = None
    """When premium ends (from an activation code); null on free or for premium set by hand."""
    limits: list[LimitUsage]


@dataclass(frozen=True)
class _Row:
    limit: str
    used: int


def _view(account: User | Organization, rows: list[_Row], now: datetime | None) -> PlanUsage:
    plan = effective_plan(account, now)
    return PlanUsage(
        plan=plan,
        plan_expires_at=account.plan_expires_at if plan == "premium" else None,
        limits=[
            LimitUsage(
                limit=r.limit,
                used=r.used,
                max=LIMITS[r.limit][plan],
                resets_at=_resets_at(r.limit, now),
            )
            for r in rows
        ],
    )


def user_usage(session: Session, user: User, *, now: datetime | None = None) -> PlanUsage:
    limits = ("agent_runs_per_week", "documents")
    rows = [_Row(limit, _user_used(session, user, limit, now)) for limit in limits]
    return _view(user, rows, now)


def organization_usage(
    session: Session, org: Organization, *, now: datetime | None = None
) -> PlanUsage:
    if org.kind == "university":
        return PlanUsage(plan=effective_plan(org, now), limits=[])
    limits = ("active_postings", "contact_requests_per_week")
    rows = [_Row(limit, _organization_used(session, org, limit, now)) for limit in limits]
    return _view(org, rows, now)
