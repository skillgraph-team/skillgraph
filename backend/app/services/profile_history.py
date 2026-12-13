"""Profile history (M12.7, D-046): what each rebuild changed, and why.

    before = snapshot(session, user)       # before the skills are rewritten
    ... rebuild ...
    record_changes(session, user, before, cause="rebuild", build_id=run_id)
    page = list_history(session, user, page=1, page_size=20)

`record_changes` compares each skill's status and confidence before and after and adds
one `profile_changes` row per skill that was added, removed, or whose status or
confidence moved, with the cause and a copy of the evidence behind its new state
(type, source, judgement, reason code). A rebuild that changes nothing records nothing.
Every place that rewrites skills calls it: `build_profile` and `recompute_skills`
(app/services/skill_profile.py) and `save_agent_profile` (app/services/agent_profile.py).
Flushes but never commits.
"""

import uuid
from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import Evidence, ProfileChange, Skill, User, UserSkill, UserSkillEvidence
from app.db.values import Confidence, ProfileChangeCause, ProfileChangeKind, Status

STATUS_ORDER = ("unverified", "claimed", "demonstrated", "assessed")
CONFIDENCE_ORDER = ("low", "medium", "high")


@dataclass(frozen=True)
class State:
    status: str
    confidence: str


def snapshot(session: Session, user: User) -> dict[str, State]:
    """Each skill's status and confidence now."""
    session.flush()
    return {
        row.skill_id: State(row.status, row.confidence)
        for row in session.scalars(select(UserSkill).where(UserSkill.user_id == user.id))
    }


def _evidence(session: Session, user: User, skill_ids: set[str]) -> dict[str, list[dict[str, Any]]]:
    found: dict[str, list[dict[str, Any]]] = defaultdict(list)
    if not skill_ids:
        return found
    rows = session.execute(
        select(UserSkill.skill_id, Evidence.type, Evidence.source_id, UserSkillEvidence)
        .join(UserSkillEvidence, UserSkillEvidence.user_skill_id == UserSkill.id)
        .join(Evidence, Evidence.id == UserSkillEvidence.evidence_id)
        .where(UserSkill.user_id == user.id, UserSkill.skill_id.in_(skill_ids))
        .order_by(Evidence.type, UserSkillEvidence.reason_code)
    )
    for skill_id, kind, source_id, link in rows:
        found[skill_id].append(
            {
                "type": kind,
                "source_id": str(source_id) if source_id else None,
                "judgement": link.judgement,
                "reason_code": link.reason_code,
            }
        )
    return found


def record_changes(
    session: Session,
    user: User,
    before: dict[str, State],
    *,
    cause: ProfileChangeCause,
    build_id: uuid.UUID | None = None,
) -> int:
    """Add a row per changed skill; returns how many."""
    after = snapshot(session, user)
    changed = {s for s in before.keys() & after.keys() if before[s] != after[s]}
    added = after.keys() - before.keys()
    removed = before.keys() - after.keys()
    evidence = _evidence(session, user, changed | added)
    build = build_id or uuid.uuid4()
    now = datetime.now(UTC)  # not the transaction's start: one transaction may build twice
    rows: list[ProfileChange] = []
    for skill_id in sorted(added | removed | changed):
        old, new = before.get(skill_id), after.get(skill_id)
        kind: ProfileChangeKind = (
            "added" if old is None else "removed" if new is None else "changed"
        )
        rows.append(
            ProfileChange(
                user_id=user.id,
                build_id=build,
                skill_id=skill_id,
                change=kind,
                cause=cause,
                status_before=old.status if old else None,
                confidence_before=old.confidence if old else None,
                status_after=new.status if new else None,
                confidence_after=new.confidence if new else None,
                evidence=evidence.get(skill_id, []),
                created_at=now,
            )
        )
    session.add_all(rows)
    session.flush()
    return len(rows)


# --- reading -------------------------------------------------------------------------------


class ChangeView(BaseModel):
    id: uuid.UUID
    build_id: uuid.UUID
    skill_id: str
    names: dict[str, str]
    """The skill's name in en / fr / ar (M12.8), for the history screens."""
    change: ProfileChangeKind
    cause: ProfileChangeCause
    status_before: Status | None
    confidence_before: Confidence | None
    status_after: Status | None
    confidence_after: Confidence | None
    status_move: str | None
    """`up` / `down` when the status moved, else null."""
    confidence_move: str | None
    evidence: list[dict[str, Any]]
    created_at: datetime


class HistoryPage(BaseModel):
    items: list[ChangeView]
    total: int
    page: int
    page_size: int


def _move(order: tuple[str, ...], before: str | None, after: str | None) -> str | None:
    if before is None or after is None or before == after:
        return None
    return "up" if order.index(after) > order.index(before) else "down"


def list_history(session: Session, user: User, *, page: int, page_size: int) -> HistoryPage:
    """The user's changes, newest first (rows of one rebuild by skill id)."""
    where = ProfileChange.user_id == user.id
    total = session.scalar(select(func.count()).select_from(ProfileChange).where(where)) or 0
    rows = session.execute(
        select(ProfileChange, Skill)
        .join(Skill, Skill.id == ProfileChange.skill_id)
        .where(where)
        .order_by(ProfileChange.created_at.desc(), ProfileChange.build_id, ProfileChange.skill_id)
        .limit(page_size)
        .offset((page - 1) * page_size)
    )
    items = [
        ChangeView(
            id=row.id,
            build_id=row.build_id,
            skill_id=row.skill_id,
            names={
                "en": skill.name_en,
                "fr": skill.name_fr or skill.name_en,
                "ar": skill.name_ar or skill.name_en,
            },
            change=row.change,
            cause=row.cause,
            status_before=row.status_before,
            confidence_before=row.confidence_before,
            status_after=row.status_after,
            confidence_after=row.confidence_after,
            status_move=_move(STATUS_ORDER, row.status_before, row.status_after),
            confidence_move=_move(CONFIDENCE_ORDER, row.confidence_before, row.confidence_after),
            evidence=row.evidence,
            created_at=row.created_at,
        )
        for row, skill in rows
    ]
    return HistoryPage(items=items, total=total, page=page, page_size=page_size)
