"""The roles a profile most likely fits (M21.1, D-053): a fixed list of entry-level roles,
each with the skills it asks for (`data/roles.csv`, `data/role_skills.csv`), compared with
the profile by the same rule as an internship (app/skills/posting_match.py).

    for fit in rank_roles(profile_skills, read_roles(), parents=parents):
        fit.role.id, fit.result.category, fit.result.details.matched ...
    closest_roles(requirements, read_roles(), parents=parents)   # {"backend-developer"}

A role's first skill in the file is its core skill: without it the role isn't listed at
all. Otherwise the skills every developer has (Git, databases) would make a backend
student a "partial" mobile developer.

`rank_roles`: strong first, then partial, then weak; within a category by score, then in
the file's order.

`closest_roles` says which role a posting is for, to show internships under a role. The
posting's skills are treated as a full profile and compared with every role: the role it
covers best is the closest, if it covers at least `CLOSE_ENOUGH` of it. Several roles
when they tie; none for a posting unlike all of them. Titles aren't used: they come in two
languages and say little ("Summer internship").
"""

import csv
from collections.abc import Iterable, Mapping, Sequence
from functools import cache
from pathlib import Path
from typing import cast

from pydantic import BaseModel

from app.db.values import Importance
from app.opportunities.requirements import PostingRequirements, SkillRequirement
from app.skills.posting_match import (
    MatchResult,
    ProfileSkill,
    match_posting,
)

DATA = Path(__file__).parent / "data"
CLOSE_ENOUGH = 0.5
_ORDER = {"strong": 0, "partial": 1, "weak": 2}


class Role(BaseModel):
    id: str
    names: dict[str, str]
    requirements: PostingRequirements

    @property
    def core(self) -> str:
        return self.requirements.skills[0].skill_id


class RoleFit(BaseModel):
    role: Role
    result: MatchResult


@cache
def read_roles(folder: Path = DATA) -> tuple[Role, ...]:
    skills: dict[str, list[SkillRequirement]] = {}
    for row in _rows(folder / "role_skills.csv"):
        skills.setdefault(row["role_id"], []).append(
            SkillRequirement(
                skill_id=row["skill_id"],
                importance=cast(Importance, row["importance"]),
                raw_text=row["skill_id"],
            )
        )
    return tuple(
        Role(
            id=row["id"],
            names={"en": row["name_en"], "fr": row["name_fr"], "ar": row["name_ar"]},
            requirements=PostingRequirements(
                skills=skills[row["id"]], experience=[], qualifications=[]
            ),
        )
        for row in _rows(folder / "roles.csv")
    )


def _rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def rank_roles(
    profile: Iterable[ProfileSkill], roles: Sequence[Role], *, parents: Mapping[str, set[str]]
) -> list[RoleFit]:
    skills = list(profile)
    fits = [
        RoleFit(role=role, result=match_posting(skills, role.requirements, parents=parents))
        for role in roles
    ]
    fits = [f for f in fits if f.role.core not in {m.skill_id for m in f.result.details.missing}]
    return sorted(fits, key=lambda f: (_ORDER[f.result.category], -f.result.score))


def closest_roles(
    requirements: PostingRequirements, roles: Sequence[Role], *, parents: Mapping[str, set[str]]
) -> set[str]:
    asked = [
        ProfileSkill(skill_id=s.skill_id, status="assessed", confidence="high")
        for s in requirements.skills
    ]
    scores = {f.role.id: f.result.score for f in rank_roles(asked, roles, parents=parents)}
    best = max(scores.values(), default=0.0)
    return (
        {id_ for id_, score in scores.items() if score == best} if best >= CLOSE_ENOUGH else set()
    )
