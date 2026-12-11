"""How a user's skills group in the skill list, for the skill graph view (M16.4).

`skill_relations(user)` starts from the user's skills that aren't hidden and climbs the
skill list (`skill_relations` table: postgresql → sql → databases) to the top:
- `groups`: every skill above them that the user doesn't have themselves, with its
  names in the three languages, sorted by id;
- `relations`: every child → parent link on the way up.
The frontend draws the user's own skills (GET /skills) and these groups as nodes, and
the relations as edges. Reads only.
"""

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Skill, SkillRelation, User, UserSkill


class GroupNode(BaseModel):
    skill_id: str
    names: dict[str, str]


class Relation(BaseModel):
    child_id: str
    parent_id: str


class SkillRelations(BaseModel):
    groups: list[GroupNode]
    relations: list[Relation]


def skill_relations(session: Session, user: User) -> SkillRelations:
    own = set(
        session.scalars(
            select(UserSkill.skill_id).where(
                UserSkill.user_id == user.id, UserSkill.hidden.is_(False)
            )
        )
    )
    parents: dict[str, list[str]] = {}
    for child, parent in session.execute(select(SkillRelation.child_id, SkillRelation.parent_id)):
        parents.setdefault(child, []).append(parent)

    relations: set[tuple[str, str]] = set()
    seen, todo = set(own), list(own)
    while todo:  # bounded: each skill is visited once
        child = todo.pop()
        for parent in parents.get(child, []):
            relations.add((child, parent))
            if parent not in seen:
                seen.add(parent)
                todo.append(parent)

    group_ids = sorted(seen - own)
    rows = {s.id: s for s in session.scalars(select(Skill).where(Skill.id.in_(group_ids)))}
    return SkillRelations(
        groups=[
            GroupNode(
                skill_id=skill_id,
                names={
                    "en": rows[skill_id].name_en,
                    "fr": rows[skill_id].name_fr or rows[skill_id].name_en,
                    "ar": rows[skill_id].name_ar or rows[skill_id].name_en,
                },
            )
            for skill_id in group_ids
        ],
        relations=[Relation(child_id=c, parent_id=p) for c, p in sorted(relations)],
    )
