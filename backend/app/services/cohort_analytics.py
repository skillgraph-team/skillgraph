"""Cohort analytics for institutions (M15.3, D-026, docs/design/institutions.md §3–§4).

`analytics(user, org_id, cohort_id, posting_ids)`, step by step:
1. Members of a verified university or training center only (`require_institution`);
   the cohort, if given, must be theirs. Audited `cohort_viewed`.
2. Who counts: `linked_students` (M15.2), read now. Below 10 students the whole answer
   is withheld (`withheld: true`, no figures).
3. **Skills:** for each skill, students holding it at each status (claimed /
   demonstrated / assessed) and in total; hidden and disputed skills don't count.
4. **Gaps** (up to 5 postings students can see): for each skill the posting asks for,
   students for whom the rules (M7.3, as in their own matching) find it matched, to
   strengthen or missing.
5. **Protection** (app/analytics/protection.py): counts under 10 hidden; for the
   whole institution, any count that would reveal what a cohort hides once the cohorts'
   visible counts are subtracted is hidden too; then, in every row, a lone hidden cell
   takes a second one with it. Skill rows showing nothing are left out; at most 50 rows,
   the most held first.

Changes over time aren't here: they need stored snapshots, which D-026 ("computed when
asked, never stored", instant unlinking) doesn't allow yet. Reads only, plus the audit
entry. Flushes but never commits.
"""

import uuid
from collections import Counter, defaultdict
from collections.abc import Sequence

from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.analytics.protection import MIN_GROUP, against_parts, protect_row, visible
from app.db.models import Cohort, Opportunity, User, UserSkill
from app.services import audit
from app.services.institutions import LinkNotFoundError, linked_students, require_institution
from app.services.matches import (
    SkillCatalogueNames,
    posting_for_matching,
    profile_for_matching,
    skill_names,
    skill_parents,
)
from app.skills.posting_match import ProfileSkill, match_posting

STATUSES = ("claimed", "demonstrated", "assessed")
GROUPS = ("matched", "to_strengthen", "missing")
MAX_ROWS = 50

Table = dict[str, Counter[str]]
"""Row (skill id) → cell (status or match group) → number of students."""


class SkillRow(BaseModel):
    skill_id: str
    names: dict[str, str]
    total: int | None
    claimed: int | None
    demonstrated: int | None
    assessed: int | None


class GapRow(BaseModel):
    skill_id: str
    names: dict[str, str]
    importance: str
    matched: int | None
    to_strengthen: int | None
    missing: int | None


class PostingGaps(BaseModel):
    posting_id: uuid.UUID
    title: str
    skills: list[GapRow]


class Analytics(BaseModel):
    cohort_id: uuid.UUID | None
    students: int | None
    """None below 10, or when it would reveal a cohort's hidden size."""
    withheld: bool
    skills: list[SkillRow]
    gaps: list[PostingGaps]


class _Figures(BaseModel):
    """What one group shows, after protection: the parts the whole is checked against."""

    size: int | None
    skills: dict[str, tuple[dict[str, int | None], int | None]]
    gaps: dict[uuid.UUID, dict[str, dict[str, int | None]]]


def analytics(
    session: Session,
    user: User,
    org_id: uuid.UUID,
    cohort_id: uuid.UUID | None,
    posting_ids: Sequence[uuid.UUID],
) -> Analytics:
    require_institution(session, user, org_id)
    cohorts = list(session.scalars(select(Cohort.id).where(Cohort.organization_id == org_id)))
    if cohort_id is not None and cohort_id not in cohorts:
        raise LinkNotFoundError(cohort_id)
    audit.record(session, "cohort_viewed", actor=user.id, organization=org_id,
                 details={"cohort_id": str(cohort_id) if cohort_id else None,
                          "postings": [str(p) for p in posting_ids]})  # fmt: skip

    names = skill_names(session)
    students = list(session.scalars(linked_students(org_id, cohort_id)))
    if len(students) < MIN_GROUP:
        return Analytics(cohort_id=cohort_id, students=None, withheld=True, skills=[], gaps=[])
    postings = {p: posting_for_matching(session, p, "rules") for p in posting_ids}
    whole = _raw(session, students, postings)
    if cohort_id is not None:
        shown = _protect(whole, len(students))
    else:
        parts = [
            _protect(_raw(session, ids, postings), len(ids)) if len(ids) >= MIN_GROUP else None
            for ids in (list(session.scalars(linked_students(org_id, c))) for c in cohorts)
        ]
        shown = _protect(whole, len(students), parts)
    return _answer(session, cohort_id, shown, postings, names)


class _Raw(BaseModel):
    skills: dict[str, dict[str, int]]
    gaps: dict[uuid.UUID, dict[str, dict[str, int]]]


def _raw(session: Session, students: list[uuid.UUID], postings: dict) -> _Raw:  # type: ignore[type-arg]
    skills: Table = defaultdict(Counter)
    for skill_id, status, count in session.execute(
        select(UserSkill.skill_id, UserSkill.status, func.count())
        .where(
            UserSkill.user_id.in_(students),
            UserSkill.hidden.is_(False),
            UserSkill.disputed.is_(False),
            UserSkill.status.in_(STATUSES),
        )
        .group_by(UserSkill.skill_id, UserSkill.status)
    ):
        skills[skill_id][status] = count
    gaps: dict[uuid.UUID, Table] = {p: defaultdict(Counter) for p in postings}
    if postings:
        parents = skill_parents(session)
        for student_id in students:
            profile = [
                ProfileSkill(skill_id=s.skill_id, status=s.status, confidence=s.confidence)
                for s in profile_for_matching(session, session.get_one(User, student_id))
            ]
            for posting_id, posting in postings.items():
                details = match_posting(profile, posting.requirements, parents=parents).details
                for group in GROUPS:
                    for item in getattr(details, group):
                        gaps[posting_id][item.skill_id][group] += 1
    return _Raw(
        skills={k: dict(v) for k, v in skills.items()},
        gaps={p: {k: dict(v) for k, v in t.items()} for p, t in gaps.items()},
    )


def _protect(raw: _Raw, size: int, parts: list[_Figures | None] | None = None) -> _Figures:
    def checked(value: int, part_values: list[int | None]) -> int | None:
        return visible(value) if parts is None else against_parts(value, part_values)

    def part_cells(get) -> list[int | None]:  # type: ignore[no-untyped-def]
        return [None if p is None else get(p) for p in parts or []]

    shown_size = checked(size, part_cells(lambda p: p.size))
    skills: dict[str, tuple[dict[str, int | None], int | None]] = {}
    for skill_id, counts in raw.skills.items():
        total = checked(
            sum(counts.values()),
            part_cells(lambda p, s=skill_id: p.skills.get(s, ({}, 0))[1]),
        )
        cells = {
            status: checked(
                counts.get(status, 0),
                part_cells(lambda p, s=skill_id, st=status: p.skills.get(s, ({}, 0))[0].get(st, 0)),
            )
            for status in STATUSES
        }
        skills[skill_id] = protect_row(cells, total)
    gaps: dict[uuid.UUID, dict[str, dict[str, int | None]]] = {}
    for posting_id, table in raw.gaps.items():
        gaps[posting_id] = {}
        for skill_id, counts in table.items():
            cells = {
                group: checked(
                    counts.get(group, 0),
                    part_cells(
                        lambda p, pid=posting_id, s=skill_id, g=group: (
                            p.gaps.get(pid, {}).get(s, {}).get(g, 0)
                        )
                    ),
                )
                for group in GROUPS
            }
            gaps[posting_id][skill_id] = protect_row(cells, shown_size)[0]
    return _Figures(size=shown_size, skills=skills, gaps=gaps)


def _answer(
    session: Session,
    cohort_id: uuid.UUID | None,
    shown: _Figures,
    postings: dict,  # type: ignore[type-arg]
    names: SkillCatalogueNames,
) -> Analytics:
    def named(skill_id: str) -> dict[str, str]:
        return names.get(skill_id, {"en": skill_id, "fr": skill_id, "ar": skill_id})

    rows = [
        SkillRow(skill_id=s, names=named(s), total=total, **cells)
        for s, (cells, total) in shown.skills.items()
        if total is not None or any(v is not None for v in cells.values())
    ]
    rows.sort(key=lambda r: (r.total is None, -(r.total or 0), r.skill_id))
    gaps = []
    for posting_id, posting in postings.items():
        importance = {r.skill_id: r.importance for r in posting.requirements.skills}
        title = session.get_one(Opportunity, posting_id).title
        gaps.append(
            PostingGaps(
                posting_id=posting_id,
                title=title,
                skills=[
                    GapRow(
                        skill_id=s,
                        names=named(s),
                        importance=importance.get(s, "required"),
                        **cells,
                    )  # fmt: skip
                    for s, cells in shown.gaps[posting_id].items()
                ],
            )
        )
    return Analytics(
        cohort_id=cohort_id, students=shown.size, withheld=False, skills=rows[:MAX_ROWS], gaps=gaps
    )
