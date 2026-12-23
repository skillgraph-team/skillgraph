"""Whether a match rests on the CV only (M18.5, D-048), from the user's evidence as it is
now: nothing is stored, and a match's score, category and label never change.

    basis = match_basis(session, user)   # two queries, whatever the number of matches
    basis.cv_only(match)

The rule itself is `is_cv_only` in app/skills/code_check.py.
"""

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Evidence, Match, Skill, User, UserSkill, UserSkillEvidence
from app.skills.code_check import NOT_CHECKABLE_CATEGORIES, is_cv_only, is_on_cv
from app.skills.status_rules import Link


@dataclass(frozen=True)
class MatchBasis:
    on_cv: frozenset[str]
    """Skills the CV supports."""
    backed: frozenset[str]
    """Skills something other than the CV supports."""
    not_checkable: frozenset[str]
    """Skills of the skill list that code can't show (communication, French...)."""

    def cv_only(self, match: Match) -> bool:
        return is_cv_only(
            match.details.get("skills", []),
            on_cv=self.on_cv,
            backed=self.backed,
            not_checkable=self.not_checkable,
        )


def match_basis(session: Session, user: User) -> MatchBasis:
    supporting = session.execute(
        select(UserSkill.skill_id, UserSkillEvidence.reason_code, Evidence)
        .join(UserSkillEvidence, UserSkillEvidence.user_skill_id == UserSkill.id)
        .join(Evidence, Evidence.id == UserSkillEvidence.evidence_id)
        .where(UserSkill.user_id == user.id, UserSkillEvidence.judgement == "supports")
    )
    on_cv: set[str] = set()
    backed: set[str] = set()
    for skill_id, reason_code, evidence in supporting:
        link = Link(
            evidence_id=str(evidence.id),
            source_id=str(evidence.source_id) if evidence.source_id else None,
            type=evidence.type,
            judgement="supports",
            reason_code=reason_code,
            location=evidence.location,
        )
        (on_cv if is_on_cv(link) else backed).add(skill_id)
    not_checkable = session.scalars(
        select(Skill.id).where(Skill.category.in_(NOT_CHECKABLE_CATEGORIES))
    )
    return MatchBasis(
        on_cv=frozenset(on_cv), backed=frozenset(backed), not_checkable=frozenset(not_checkable)
    )
