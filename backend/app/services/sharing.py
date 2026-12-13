"""Student visibility settings (M14.2, D-025, docs/design/sharing.md).

- `get_sharing(user)` / `set_sharing(user, level, consent)`: the student's own setting.
  A level above `hidden` needs `consent=True` (`SharingConsentRequiredError`) and records
  the time; `hidden` withdraws the consent (time cleared). Changes apply at once: nothing
  on the recruiter side keeps a copy.
- **The gate for every recruiter feature (M14.3–M14.7):** `shared_students(minimum)` is
  a query of the ids of students sharing at `minimum` or more, and
  `sharing_level_of(user_id)` one student's level, read fresh on every request. A
  student without a profile row is `hidden`; a deleted account has no row at all.
- `profile_views(user)` (M14.7, sharing.md §4): which organizations listed the student in
  a search (`profile_listed`) or opened or compared their card (`profile_viewed`) in the
  last `VIEWS_KEPT_DAYS`, with counts and the latest time; never which member.
- `delete_old_views(now)` (sharing.md §4): deletes those view entries once they're older
  than `VIEWS_KEPT_DAYS`; other audit entries are kept. Run daily by `app.jobs.retention`.

Flushes but never commits.
"""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Literal

from pydantic import BaseModel
from sqlalchemy import Select, delete, func, select
from sqlalchemy.orm import Session

from app.db.models import AuditEntry, Organization, Profile, User
from app.db.values import SHARING_ORDER, SharingLevel
from app.services.profiles import get_or_create_profile

VIEWS_KEPT_DAYS = 365
"""How far back the student's list goes (sharing.md §4: views are kept 12 months)."""


class SharingConsentRequiredError(Exception):
    code = "sharing_consent_required"


class SharingView(BaseModel):
    level: SharingLevel
    consented_at: datetime | None


def get_sharing(session: Session, user: User) -> SharingView:
    profile = session.scalar(select(Profile).where(Profile.user_id == user.id))
    if profile is None:
        return SharingView(level="hidden", consented_at=None)
    return _view(profile)


def set_sharing(session: Session, user: User, level: SharingLevel, *, consent: bool) -> SharingView:
    if level != "hidden" and not consent:
        raise SharingConsentRequiredError
    profile = get_or_create_profile(session, user)
    profile.sharing_level = level
    profile.sharing_consent_at = None if level == "hidden" else datetime.now(UTC)
    session.flush()
    if level == "hidden":  # sharing.md §6: pending requests cancelled, contacts withdrawn
        from app.services.contacts import on_sharing_off  # here: contacts imports us

        on_sharing_off(session, user.id)
    return _view(profile)


class ProfileViews(BaseModel):
    organization: str
    listed: int
    """Times the student appeared in the organization's search results."""
    viewed: int
    """Times their card was opened or compared."""
    last_at: datetime


def profile_views(session: Session, user: User) -> list[ProfileViews]:
    action = AuditEntry.action
    rows = session.execute(
        select(
            Organization.name,
            func.count().filter(action == "profile_listed"),
            func.count().filter(action == "profile_viewed"),
            func.max(AuditEntry.created_at),
        )
        .join(Organization, Organization.id == AuditEntry.organization_id)
        .where(
            AuditEntry.target_user_id == user.id,
            action.in_(VIEW_ACTIONS),
            AuditEntry.created_at >= datetime.now(UTC) - timedelta(days=VIEWS_KEPT_DAYS),
        )
        .group_by(Organization.id, Organization.name)
        .order_by(func.max(AuditEntry.created_at).desc())
    ).all()
    return [
        ProfileViews(organization=name, listed=listed, viewed=viewed, last_at=last)
        for name, listed, viewed, last in rows
    ]


VIEW_ACTIONS = ("profile_listed", "profile_viewed")
"""The audit actions that record an organization seeing a student: kept 12 months."""


def delete_old_views(session: Session, *, now: datetime | None = None) -> int:
    """Delete view entries older than `VIEWS_KEPT_DAYS`; return how many were deleted."""
    cutoff = (now or datetime.now(UTC)) - timedelta(days=VIEWS_KEPT_DAYS)
    result = session.execute(
        delete(AuditEntry).where(
            AuditEntry.action.in_(VIEW_ACTIONS), AuditEntry.created_at < cutoff
        )
    )
    session.flush()
    return result.rowcount  # type: ignore[attr-defined, no-any-return]


def shared_students(
    minimum: Literal["skills", "skills_with_evidence"] = "skills",
) -> Select[uuid.UUID]:
    allowed = SHARING_ORDER[SHARING_ORDER.index(minimum) :]
    return select(Profile.user_id).where(Profile.sharing_level.in_(allowed))


def sharing_level_of(session: Session, user_id: uuid.UUID) -> SharingLevel:
    level = session.scalar(select(Profile.sharing_level).where(Profile.user_id == user_id))
    return _level(level or "hidden")


def _view(profile: Profile) -> SharingView:
    return SharingView(level=_level(profile.sharing_level), consented_at=profile.sharing_consent_at)


def _level(value: str) -> SharingLevel:
    if value == "skills":
        return "skills"
    if value == "skills_with_evidence":
        return "skills_with_evidence"
    return "hidden"
