"""The roles the user most likely fits, with their matching internships (M21.1, D-053).
Reads only: worked out from the profile each time, stored nowhere.

`likely_roles(session, user)`: every role whose core skill the profile has, best first
(app/skills/roles.py), each with
- the skills it asks for in three lists (matched, to strengthen, missing), required first;
- `self_described_only`: the required skills it matches rest only on the student's own
  words (D-051), decided as for a match;
- `opportunities`: the user's open matches, strong or partial, whose posting is closest to
  this role, at most `TOP`, best first. The rules' reading of each posting is used.
Hidden and disputed skills are left out, as in matching.
"""

import uuid

from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db.models import User
from app.services.match_basis import match_basis
from app.services.matches import (
    SkillName,
    list_matches,
    postings_for_matching,
    profile_for_matching,
    skill_names,
    skill_parents,
)
from app.skills.code_check import is_self_described_only
from app.skills.posting_match import ProfileSkill, RequirementMatch
from app.skills.roles import RoleFit, closest_roles, rank_roles, read_roles

TOP = 3


class RoleSkillView(SkillName):
    importance: str


class RoleOpportunity(BaseModel):
    id: uuid.UUID
    title: str
    organization: str
    category: str


class RoleView(BaseModel):
    role_id: str
    names: dict[str, str]
    category: str
    required_matched: int
    required_total: int
    self_described_only: bool
    matched: list[RoleSkillView]
    to_strengthen: list[RoleSkillView]
    missing: list[RoleSkillView]
    opportunities: list[RoleOpportunity]


def likely_roles(session: Session, user: User) -> list[RoleView]:
    profile = [
        ProfileSkill(skill_id=s.skill_id, status=s.status, confidence=s.confidence)
        for s in profile_for_matching(session, user)
    ]
    parents = skill_parents(session)
    fits = rank_roles(profile, read_roles(), parents=parents)
    if not fits:
        return []
    names = skill_names(session)
    basis = match_basis(session, user)
    opportunities = _opportunities_by_role(session, user, parents)

    def skills(items: list[RequirementMatch]) -> list[RoleSkillView]:
        ordered = sorted(items, key=lambda m: m.importance != "required")
        return [
            RoleSkillView(
                skill_id=m.skill_id,
                names=names.get(m.skill_id, dict.fromkeys(("en", "fr", "ar"), m.skill_id)),
                importance=m.importance,
            )
            for m in ordered
        ]

    def view(fit: RoleFit) -> RoleView:
        details = fit.result.details
        required = [s for s in fit.role.requirements.skills if s.importance == "required"]
        return RoleView(
            role_id=fit.role.id,
            names=fit.role.names,
            category=fit.result.category,
            required_matched=sum(1 for m in details.matched if m.importance == "required"),
            required_total=len(required),
            self_described_only=is_self_described_only(
                [{**m.model_dump(), "group": "matched"} for m in details.matched],
                described=basis.described,
                backed=basis.backed,
                not_checkable=basis.not_checkable,
            ),
            matched=skills(details.matched),
            to_strengthen=skills(details.to_strengthen),
            missing=skills(details.missing),
            opportunities=opportunities.get(fit.role.id, [])[:TOP],
        )

    return [view(fit) for fit in fits]


def _opportunities_by_role(
    session: Session, user: User, parents: dict[str, set[str]]
) -> dict[str, list[RoleOpportunity]]:
    good = [m for m in list_matches(session, user) if not m.posting_closed and m.category != "weak"]
    if not good:
        return {}
    requirements = {p.id: p.requirements for p in postings_for_matching(session, "rules")}
    out: dict[str, list[RoleOpportunity]] = {}
    for match in good:
        posting = match.opportunity
        if posting.id not in requirements:
            continue
        shown = RoleOpportunity(
            id=posting.id,
            title=posting.title,
            organization=posting.organization,
            category=match.category,
        )
        for role_id in closest_roles(requirements[posting.id], read_roles(), parents=parents):
            out.setdefault(role_id, []).append(shown)
    return out
