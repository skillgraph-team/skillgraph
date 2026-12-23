"""The rule-based matcher (M7.3, System A): a fixed formula for how well a profile covers
a posting's skill requirements, and a template explanation made of codes plus data.

    result = match_posting(profile_skills, requirements, parents=parents_of(relations))
    result.category   # "strong" / "partial" / "weak"
    result.score      # 0 to 1
    result.details    # matched / to_strengthen / missing skills + explanation codes

How it works, step by step:
1. For each skill the posting asks for, find the profile's best skill for it: the skill
   itself, or one below it in the skill list's hierarchy ("PostgreSQL" covers a
   requirement for "Databases"; it is reported with `via: "postgresql"`). Hidden skills
   must be left out by the caller (evidence model §8: hidden skills aren't matched).
2. Each requirement gets a value from that skill's status and confidence:
   `STATUS_VALUE[status] * CONFIDENCE_VALUE[confidence]`, 0 if the profile lacks it.
3. It goes in one of three lists (the words of docs/design/localization.md §5):
   - `matched`: claimed, demonstrated or assessed, with medium or high confidence;
   - `to_strengthen`: present, but unverified or with low confidence;
   - `missing`: not in the profile.
4. Score = the weighted average of the values, required skills weighing 1 and
   nice-to-have ones `NICE_WEIGHT`. A posting with no skill requirement scores 0.
5. Category: `strong` if the posting requires at least one skill, every required skill
   is matched and the score is at least `STRONG_SCORE`; `partial` if the score is at
   least `PARTIAL_SCORE`; else `weak`. A posting that lists no required skill doesn't
   say what the job needs, so it's never `strong`.
6. The explanation is a list of `{"code", "data"}` items (`ExplanationItem`), never
   sentences; the frontend turns them into text in the user's language.

Experience and qualifications aren't compared: System A knows nothing about the
person's years or studies beyond their skills. They're passed on as
`experience_asked` / `qualification_asked` items so the screen can show them.
"""

from collections import defaultdict
from collections.abc import Iterable, Mapping
from typing import Any, Literal

from pydantic import BaseModel

from app.db.values import Confidence, Importance, Status
from app.opportunities.requirements import PostingRequirements

MatchCategory = Literal["strong", "partial", "weak"]

STATUS_VALUE: dict[Status, float] = {
    "assessed": 1.0,
    "demonstrated": 1.0,
    "claimed": 0.7,
    "unverified": 0.3,
}
CONFIDENCE_VALUE: dict[Confidence, float] = {"high": 1.0, "medium": 0.9, "low": 0.7}
NICE_WEIGHT = 0.5
STRONG_SCORE = 0.7
PARTIAL_SCORE = 0.4


class ProfileSkill(BaseModel):
    """One skill of the profile, as the matcher needs it (no evidence, no user data)."""

    skill_id: str
    status: Status
    confidence: Confidence


class RequirementMatch(BaseModel):
    skill_id: str
    importance: Importance
    status: Status | None = None
    confidence: Confidence | None = None
    via: str | None = None
    """The profile's skill that covers it, when it's a narrower one."""
    value: float = 0.0


class ExplanationItem(BaseModel):
    code: str
    data: dict[str, Any]


class MatchDetails(BaseModel):
    matched: list[RequirementMatch]
    to_strengthen: list[RequirementMatch]
    missing: list[RequirementMatch]
    explanation: list[ExplanationItem]


class MatchResult(BaseModel):
    category: MatchCategory
    score: float
    details: MatchDetails


def parents_of(relations: Iterable[tuple[str, str]]) -> dict[str, set[str]]:
    """(child, parent) pairs -> each skill's direct parents."""
    parents: dict[str, set[str]] = defaultdict(set)
    for child, parent in relations:
        parents[child].add(parent)
    return dict(parents)


def match_posting(
    profile: Iterable[ProfileSkill],
    requirements: PostingRequirements,
    *,
    parents: Mapping[str, set[str]] | None = None,
) -> MatchResult:
    best = _best_by_requirement(list(profile), parents or {})
    matched: list[RequirementMatch] = []
    to_strengthen: list[RequirementMatch] = []
    missing: list[RequirementMatch] = []
    total = weight_sum = 0.0
    for req in requirements.skills:
        found = best.get(req.skill_id)
        item = RequirementMatch(skill_id=req.skill_id, importance=req.importance)
        if found is None:
            missing.append(item)
        else:
            skill, via = found
            item.status, item.confidence = skill.status, skill.confidence
            item.via = via
            item.value = round(STATUS_VALUE[skill.status] * CONFIDENCE_VALUE[skill.confidence], 3)
            strong_enough = skill.status != "unverified" and skill.confidence != "low"
            (matched if strong_enough else to_strengthen).append(item)
        weight = 1.0 if req.importance == "required" else NICE_WEIGHT
        total += weight * item.value
        weight_sum += weight

    score = round(total / weight_sum, 3) if weight_sum else 0.0
    required_ok = any(m.importance == "required" for m in matched) and all(
        m.importance != "required" for m in [*to_strengthen, *missing]
    )
    category: MatchCategory = (
        "strong"
        if required_ok and score >= STRONG_SCORE
        else "partial"
        if score >= PARTIAL_SCORE
        else "weak"
    )
    details = MatchDetails(
        matched=matched,
        to_strengthen=to_strengthen,
        missing=missing,
        explanation=_explanation(category, matched, to_strengthen, missing, requirements),
    )
    return MatchResult(category=category, score=score, details=details)


def _best_by_requirement(
    profile: list[ProfileSkill], parents: Mapping[str, set[str]]
) -> dict[str, tuple[ProfileSkill, str | None]]:
    """For every skill id the profile covers (its own skills and all their ancestors),
    the profile skill with the highest value, and `via` when it's a narrower one."""
    best: dict[str, tuple[ProfileSkill, str | None]] = {}

    def value(skill: ProfileSkill) -> float:
        return STATUS_VALUE[skill.status] * CONFIDENCE_VALUE[skill.confidence]

    for skill in profile:
        for covered in _self_and_ancestors(skill.skill_id, parents):
            via = None if covered == skill.skill_id else skill.skill_id
            old = best.get(covered)
            # the skill itself wins a tie over a narrower one
            if (
                old is None
                or value(skill) > value(old[0])
                or (value(skill) == value(old[0]) and via is None)
            ):
                best[covered] = (skill, via)
    return best


def _self_and_ancestors(skill_id: str, parents: Mapping[str, set[str]]) -> set[str]:
    seen = {skill_id}
    todo = [skill_id]
    while todo:
        for parent in parents.get(todo.pop(), ()):
            if parent not in seen:
                seen.add(parent)
                todo.append(parent)
    return seen


def _explanation(
    category: MatchCategory,
    matched: list[RequirementMatch],
    to_strengthen: list[RequirementMatch],
    missing: list[RequirementMatch],
    requirements: PostingRequirements,
) -> list[ExplanationItem]:
    """The fixed template. Each item is a code (translated by the frontend under
    `matches.explanation.<code>`) and the data it fills in."""

    def ids(items: list[RequirementMatch], importance: Importance) -> list[str]:
        return [m.skill_id for m in items if m.importance == importance]

    required_total = sum(1 for r in requirements.skills if r.importance == "required")
    nice_total = len(requirements.skills) - required_total
    out = [
        ExplanationItem(
            code=f"summary_{category}" if required_total else "summary_no_required",
            data={
                "required_matched": len(ids(matched, "required")),
                "required_total": required_total,
                "nice_matched": len(ids(matched, "nice_to_have")),
                "nice_total": nice_total,
            },
        )
    ]
    for code, items, importance in (
        ("required_missing", missing, "required"),
        ("required_to_strengthen", to_strengthen, "required"),
        ("required_matched", matched, "required"),
        ("nice_matched", matched, "nice_to_have"),
        ("nice_missing", missing, "nice_to_have"),
    ):
        skill_ids = ids(items, importance)  # type: ignore[arg-type]
        if skill_ids:
            out.append(ExplanationItem(code=code, data={"skill_ids": skill_ids}))
    for exp in requirements.experience:
        if exp.importance == "required":
            out.append(
                ExplanationItem(
                    code="experience_asked",
                    data={"min_years": exp.min_years, "raw_text": exp.raw_text},
                )
            )
    for qual in requirements.qualifications:
        if qual.importance == "required":
            data = {"raw_text": qual.raw_text}
            out.append(ExplanationItem(code="qualification_asked", data=data))
    return out
