"""Gap analysis (M8.1): for one match, which skills the posting asks for are missing, which
are weak, and which are satisfied, most important first. A fixed rule, the same for every
system: it reads the match's skills (`FinalSkill`, app/agents/matching.py), whoever made
the match. The Development Agent (M8.2) turns the gaps into next steps.

    analysis = analyse_gaps(match_skills, raw_text={"python": "Python and SQL."})
    analysis.missing / analysis.weak / analysis.satisfied
    analysis.gaps()            # missing and weak together, by priority (1 = most important)

How it works, step by step:
1. Each skill goes in one list by its match group:
   - `missing`: not in the profile;
   - `weak` (the screens' "to strengthen"): in the profile, but unverified or with low
     confidence, or lowered by the Matching Agent;
   - `satisfied`: matched, or covered by an alternative the posting accepts.
2. In every list, required skills come before nice-to-have ones. Then:
   - missing skills keep the posting's order (the order it lists them in);
   - weak skills go weakest first (status × confidence, the matcher's value, T-261),
     then in the posting's order.
3. `gaps()` gives the order of importance across lists: required missing, required weak,
   nice-to-have missing, nice-to-have weak, numbered from 1 (`priority`).

Each gap keeps the posting's words (`raw_text`), and a weak one its status, confidence and
the evidence it rests on, so a recommendation can say what is missing and why.
"""

from collections.abc import Mapping, Sequence
from typing import Literal

from pydantic import BaseModel

from app.agents.matching import FinalSkill
from app.db.values import Confidence, Importance, Status
from app.skills.posting_match import CONFIDENCE_VALUE, STATUS_VALUE

GapKind = Literal["missing", "weak"]


class Gap(BaseModel):
    skill_id: str
    importance: Importance
    kind: GapKind
    raw_text: str
    """The posting's words asking for it."""
    status: Status | None = None
    confidence: Confidence | None = None
    evidence_id: str | None = None
    """For a weak skill: the piece it rests on."""
    via: str | None = None
    priority: int = 0
    """1 = most important; set by `gaps()`."""


class Satisfied(BaseModel):
    skill_id: str
    importance: Importance
    status: Status | None = None
    confidence: Confidence | None = None
    evidence_id: str | None = None
    via: str | None = None
    alternative_id: str | None = None
    """When the posting accepts another skill the profile has instead."""


class GapAnalysis(BaseModel):
    missing: list[Gap]
    weak: list[Gap]
    satisfied: list[Satisfied]

    def gaps(self) -> list[Gap]:
        """Missing and weak together, most important first, with `priority` set."""
        ordered = [
            *[g for g in self.missing if g.importance == "required"],
            *[g for g in self.weak if g.importance == "required"],
            *[g for g in self.missing if g.importance == "nice_to_have"],
            *[g for g in self.weak if g.importance == "nice_to_have"],
        ]
        return [g.model_copy(update={"priority": i}) for i, g in enumerate(ordered, start=1)]

    def required_gaps(self) -> list[Gap]:
        return [g for g in self.gaps() if g.importance == "required"]


def analyse_gaps(
    skills: Sequence[FinalSkill], raw_text: Mapping[str, str] | None = None
) -> GapAnalysis:
    """`skills`: a match's skills in the posting's order; `raw_text`: the posting's words
    for each skill id (a saved match has them in its skills already)."""
    words = raw_text or {}
    position = {s.skill_id: i for i, s in enumerate(skills)}
    missing: list[Gap] = []
    weak: list[Gap] = []
    satisfied: list[Satisfied] = []
    for s in skills:
        if s.group in ("matched", "covered_by_alternative"):
            satisfied.append(
                Satisfied(
                    skill_id=s.skill_id,
                    importance=s.importance,
                    status=s.status,
                    confidence=s.confidence,
                    evidence_id=s.evidence_id,
                    via=s.via,
                    alternative_id=s.alternative_id,
                )
            )
            continue
        gap = Gap(
            skill_id=s.skill_id,
            importance=s.importance,
            kind="missing" if s.group == "missing" else "weak",
            raw_text=words.get(s.skill_id, ""),
            status=s.status if s.group != "missing" else None,
            confidence=s.confidence if s.group != "missing" else None,
            evidence_id=s.evidence_id if s.group != "missing" else None,
            via=s.via,
        )
        (missing if gap.kind == "missing" else weak).append(gap)

    def required_first(skill_id: str, importance: Importance) -> tuple[int, int]:
        return (0 if importance == "required" else 1, position[skill_id])

    missing.sort(key=lambda g: required_first(g.skill_id, g.importance))
    weak.sort(key=lambda g: (required_first(g.skill_id, g.importance)[0], _value(g),
                             position[g.skill_id]))  # fmt: skip
    satisfied.sort(key=lambda s: required_first(s.skill_id, s.importance))
    return GapAnalysis(missing=missing, weak=weak, satisfied=satisfied)


def _value(gap: Gap) -> float:
    """How well the profile supports it (the matcher's value); weakest first."""
    if gap.status is None or gap.confidence is None:
        return 0.0
    return STATUS_VALUE[gap.status] * CONFIDENCE_VALUE[gap.confidence]
