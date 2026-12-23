"""The Matching Agent (M7.5, System C): compares one profile with one posting and gives a
category, each required / nice-to-have skill as matched, to strengthen, missing or
covered by an alternative, and an explanation in the user's language that cites the
evidence (docs/design/match-explanations.md).

    context = matching_context(posting_title, posting_text, rules_result, requirements,
                               skills, catalogue, background)       # task "explain_match"
    matching_runner(llm)(message)
    # {"category", "level_fits", "skills": [...], "headline", "explanation", "next_step",
    #  "corrections": [...], "explained_by": "agent"}

How it works, step by step:
1. The rules compare first (`app/skills/posting_match.py`): for each skill the posting
   asks for, the profile's best skill (itself or a narrower one) and its group. The
   workflow is `app/services/matching_workflow.py`.
2. `matching_context` gives the agent the posting, each requirement with the rules'
   group, status and its 3 strongest pieces of evidence (`EVIDENCE_PER_SKILL`, ordered by
   `TYPE_STRENGTH`), and the CV's education and experience lines (`background`) for the
   level. In an employer's comparison, a demonstrated skill that only the candidate's own
   words support is marked `only_candidate_describes` (D-051); a student's own matching
   never has the mark. The instructions are `docs/design/prompts/matching_agent.prompt.txt`, as is.
3. The agent loop (M5.1) runs it. The answer model checks the wording: no word from the
   guidelines' "avoid" list, no percentage, no evidence id or field name, length limits
   (`wording_problems`). Text in
   quotation marks is skipped, so a quote from a CV is never refused. A bad answer goes
   back to the model once to be fixed (the LLM client's repair), then counts as invalid.
4. `check_answer` makes the answer safe; it only lowers, never raises:
   - a requirement it left out gets the rules' group (`not_given`);
   - a skill can't move up from the rules' group (`upgrade_not_allowed`): the agent sees
     no evidence the rules didn't find;
   - `covered_by_alternative` needs an `alternative_id` that is another requirement
     ending `matched` (else `alternative_not_matched`), asked for in the same words of
     the posting, as in "Java or Python" (else `alternative_not_same_line`); otherwise
     the skill gets the rules' group;
   - a cited evidence id must be one of that requirement's pieces, else the strongest
     one (`evidence_not_for_skill`; just filled in when none was given);
   - `strong` needs every required skill matched or covered by an alternative, at least
     one matched, and a level that isn't `no`; otherwise `partial` (`category_capped`).
   Each change is listed in `corrections`.

No tools and no database: everything comes in the context, and a service saves the
result (M7.6).
"""

import re
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Literal, Self

from pydantic import BaseModel, Field, JsonValue, model_validator

from app.agents.evidence import EvidenceItem
from app.agents.profile import SkillCatalogue
from app.agents.runtime.definition import AgentDefinition
from app.agents.runtime.loop import run_agent
from app.agents.runtime.messages import AgentMessage
from app.agents.runtime.orchestrator import Runner
from app.agents.runtime.refs import EvidenceRef, SkillRef
from app.db.values import Confidence, Importance, Status
from app.llm.client import LLMClient
from app.opportunities.requirements import PostingRequirements
from app.skills.posting_match import MatchCategory, MatchResult, RequirementMatch

PROMPT_FILE = (
    Path(__file__).resolve().parents[3]
    / "docs"
    / "design"
    / "prompts"
    / "matching_agent.prompt.txt"
)
MATCHING_PROMPT = PROMPT_FILE.read_text(encoding="utf-8")
"""The prompt, as is. Change it there, not here."""

MatchGroup = Literal["matched", "to_strengthen", "missing", "covered_by_alternative"]
RulesGroup = Literal["matched", "to_strengthen", "missing"]
LevelFit = Literal["yes", "no", "unknown"]
Why = Literal[
    "not_given",
    "upgrade_not_allowed",
    "alternative_not_matched",
    "alternative_not_same_line",
    "evidence_not_for_skill",
    "category_capped",
]

EVIDENCE_PER_SKILL = 3
"""Pieces of evidence shown (and citable) per requirement: the strongest ones."""
MAX_BACKGROUND = 8
"""CV lines about studies and work given for the level."""
TYPE_STRENGTH: dict[str, int] = {
    "cv_experience": 0,
    "cv_project": 0,
    "manual_project": 0,
    "portfolio_project": 0,
    "repo_code": 0,
    "certificate": 1,
    "repo_language": 1,
    "user_added": 2,
    "cv_summary": 3,
    "cv_skills_list": 3,
    "cv_education": 4,
    "repo_dependency": 5,
    "repo_readme": 5,
}
"""Lower is stronger: work you can see before a line in a list, before context."""
BACKGROUND_TYPES = ("cv_education", "cv_experience", "cv_summary")

WORD_LIMITS = {"headline": 30, "explanation": 170, "next_step": 40}
"""The guidelines say 25 / about 120 / one sentence; these leave room for French."""
AVOID: tuple[str, ...] = (
    # English (docs/design/match-explanations.md §5)
    "you will get",
    "you're sure",
    "you are sure",
    "guarantee",
    "chance",
    "perfect candidate",
    "ideal candidate",
    "perfect fit",
    "the recruiter will",
    "not good enough",
    "expert",
    "mastery",
    "don't apply",
    "do not apply",
    "our ai",
    "the algorithm",
    # French
    "vous serez pris",
    "garanti",
    "candidat idéal",
    "candidate idéale",
    "candidat parfait",
    "le recruteur va",
    "pas le niveau",
    "maîtrise",
    "ne postulez pas",
    "notre ia",
    "l'algorithme",
)
QUOTED = re.compile(r"\"[^\"]*\"|“[^”]*”|«[^»]*»|`[^`]*`")
_PERCENT = re.compile(r"\d\s*%")
_INTERNAL = re.compile(
    r"\be\d+\b|evidence_id|rules_group|skill_id|to_strengthen|covered_by_alternative"
    r"|only_candidate_describes"
)
"""Evidence ids ("e12") and field names: internal words the user must never see."""


def wording_problems(text: str, field: str) -> list[str]:
    """What breaks the guidelines in one text field. Quoted text is not checked."""
    problems = []
    words = len(text.split())
    if words > WORD_LIMITS[field]:
        problems.append(f"{field} has {words} words; at most {WORD_LIMITS[field]}")
    plain = QUOTED.sub(" ", text).lower().replace("’", "'")
    problems += [f'{field} uses "{p}"' for p in AVOID if p in plain]
    if _PERCENT.search(plain):
        problems.append(f"{field} gives a percentage")
    if _INTERNAL.search(plain):
        problems.append(f"{field} shows internal ids or field names; name the source instead")
    return problems


class SkillVerdict(BaseModel):
    skill_id: SkillRef
    group: MatchGroup
    evidence_id: EvidenceRef | None = None
    alternative_id: SkillRef | None = None


class MatchingAnswer(BaseModel):
    skills: list[SkillVerdict]
    category: MatchCategory
    level_fits: LevelFit
    headline: str = Field(min_length=1, max_length=400)
    explanation: str = Field(min_length=1, max_length=2000)
    next_step: str = Field(min_length=1, max_length=400)

    @model_validator(mode="after")
    def _wording(self) -> Self:
        problems = [
            p
            for field in ("headline", "explanation", "next_step")
            for p in wording_problems(getattr(self, field), field)
        ]
        if problems:
            raise ValueError("; ".join(problems))
        return self


class MatchSkill(BaseModel):
    """One skill of the profile with its evidence, as matching sees it. Hidden skills
    must be left out by the caller (evidence model §8)."""

    skill_id: str
    status: Status
    confidence: Confidence
    evidence: list[EvidenceItem]
    self_described: bool | None = None
    """Only the person's own words support it (D-051). Set for an employer's comparison, when
    the candidate agreed to share it; None otherwise, and the agent isn't told."""


class FinalSkill(BaseModel):
    """One requirement in the final result."""

    skill_id: str
    importance: Importance
    group: MatchGroup
    evidence_id: str | None = None
    alternative_id: str | None = None
    via: str | None = None
    status: Status | None = None
    """The profile's status for it; None when it's missing. Used by
    the gap analysis (app/skills/gaps.py, M8.1)."""
    confidence: Confidence | None = None


class Correction(BaseModel):
    skill_id: str | None
    why: Why
    given: str | None


MATCHING_AGENT = AgentDefinition(
    name="matching",
    instructions=MATCHING_PROMPT,
    answer_model=MatchingAnswer,
    max_steps=3,  # an answer, and up to two corrections of unknown ids
)


def strongest_first(evidence: Sequence[EvidenceItem]) -> list[EvidenceItem]:
    return sorted(evidence, key=lambda e: TYPE_STRENGTH.get(e.type, 9))


def matching_context(
    *,
    title: str,
    text: str,
    rules: MatchResult,
    requirements: PostingRequirements,
    skills: Mapping[str, MatchSkill],
    catalogue: SkillCatalogue,
    background: Sequence[EvidenceItem] = (),
) -> dict[str, JsonValue]:
    """The agent's context. `skills`: the profile's skills by id."""
    raw_text = {r.skill_id: r.raw_text for r in requirements.skills}
    groups: list[tuple[RulesGroup, list[RequirementMatch]]] = [
        ("matched", rules.details.matched),
        ("to_strengthen", rules.details.to_strengthen),
        ("missing", rules.details.missing),
    ]
    by_id = {m.skill_id: (group, m) for group, items in groups for m in items}
    items: list[JsonValue] = []
    for req in requirements.skills:
        if req.skill_id not in by_id:  # a skill asked for twice is matched once
            continue
        group, m = by_id[req.skill_id]
        covering = skills.get(m.via or m.skill_id)
        evidence = strongest_first(covering.evidence)[:EVIDENCE_PER_SKILL] if covering else []
        skill = catalogue.skills.get(m.skill_id)
        described = covering is not None and covering.self_described is True
        mark: dict[str, JsonValue] = (
            {"only_candidate_describes": True} if described and m.status == "demonstrated" else {}
        )
        items.append(
            {
                "skill_id": m.skill_id,
                "name": skill.name_en if skill else m.skill_id,
                "importance": m.importance,
                "raw_text": raw_text[m.skill_id],
                "rules_group": group,
                "status": m.status,
                "confidence": m.confidence,
                "via": m.via,
                "evidence": [_piece(e) for e in evidence],
                **mark,
            }
        )
    return {
        "posting": {"title": title, "text": text},
        "requirements": items,
        "experience_asked": [e.raw_text for e in requirements.experience],
        "qualifications_asked": [q.raw_text for q in requirements.qualifications],
        "background": [_piece(e) for e in background[:MAX_BACKGROUND]],
    }


def background_of(skills: Sequence[MatchSkill]) -> list[EvidenceItem]:
    """The profile's lines about studies and work (education, experience, summary), each
    once, in a fixed order: what the agent reads to judge the level."""
    seen: dict[str, EvidenceItem] = {}
    for s in skills:
        for e in s.evidence:
            if e.type in BACKGROUND_TYPES and e.quote not in seen:
                seen[e.quote] = e
    order = {t: i for i, t in enumerate(BACKGROUND_TYPES)}
    return sorted(seen.values(), key=lambda e: (order[e.type], e.evidence_id))


def _piece(e: EvidenceItem) -> JsonValue:
    return {"evidence_id": e.evidence_id, "type": e.type, "quote": e.quote}


def matching_runner(llm: LLMClient) -> Runner:
    """Runs the agent on the message's context and returns the checked answer."""

    def run(message: AgentMessage) -> dict[str, JsonValue]:
        requirements = _requirements(message.context)
        known: dict[str, list[str]] = {
            "skill": [r.skill_id for r in requirements],
            "evidence": [e for r in requirements for e in r.evidence_ids],
        }
        result = run_agent(
            MATCHING_AGENT,
            task=message.task,
            context=message.context,
            language=message.language,
            llm=llm,
            known_refs=known,
        )
        final, category, corrections = check_answer(result.answer, requirements)
        return {
            "category": category,
            "level_fits": result.answer.level_fits,
            "skills": [s.model_dump(mode="json") for s in final],
            "headline": result.answer.headline,
            "explanation": result.answer.explanation,
            "next_step": result.answer.next_step,
            "corrections": [c.model_dump(mode="json") for c in corrections],
            "explained_by": "agent",
        }

    return run


class ContextRequirement(BaseModel):
    """A requirement as `matching_context` wrote it: what the checks need."""

    skill_id: str
    importance: Importance
    raw_text: str
    rules_group: RulesGroup
    via: str | None = None
    status: Status | None = None
    confidence: Confidence | None = None
    evidence_ids: list[str]

    def rules_evidence(self) -> str | None:
        """The strongest piece, for a requirement the rules found in the profile."""
        return self.evidence_ids[0] if self.rules_group != "missing" and self.evidence_ids else None


def _requirements(context: Mapping[str, JsonValue]) -> list[ContextRequirement]:
    raw = context["requirements"]
    assert isinstance(raw, list), "context must come from matching_context()"
    out = []
    for item in raw:
        assert isinstance(item, dict) and isinstance(item["evidence"], list)
        ids = [e["evidence_id"] for e in item["evidence"] if isinstance(e, dict)]
        out.append(ContextRequirement.model_validate(item | {"evidence_ids": ids}))
    return out


_RANK: dict[str, int] = {"missing": 0, "to_strengthen": 1, "matched": 2}


def check_answer(
    answer: MatchingAnswer, requirements: Sequence[ContextRequirement]
) -> tuple[list[FinalSkill], MatchCategory, list[Correction]]:
    """The safe result: one entry per requirement, in the context's order, and the
    category (see step 4 above)."""
    given: dict[str, SkillVerdict] = {}
    for verdict in answer.skills:
        given.setdefault(verdict.skill_id, verdict)
    corrections: list[Correction] = []
    final: list[FinalSkill] = []

    # 1. groups and evidence, alternatives left for step 2
    for req in requirements:
        v = given.get(req.skill_id)
        group: MatchGroup = req.rules_group
        if v is None:
            corrections.append(Correction(skill_id=req.skill_id, why="not_given", given=None))
        elif v.group == "covered_by_alternative" or _RANK[v.group] <= _RANK[req.rules_group]:
            group = v.group
        else:
            corrections.append(
                Correction(skill_id=req.skill_id, why="upgrade_not_allowed", given=v.group)
            )
        evidence_id = None
        if group in ("matched", "to_strengthen") and req.evidence_ids:
            cited = v.evidence_id if v else None
            if cited in req.evidence_ids:
                evidence_id = cited
            else:
                evidence_id = req.evidence_ids[0]
                if cited is not None:
                    corrections.append(
                        Correction(skill_id=req.skill_id, why="evidence_not_for_skill", given=cited)
                    )
        final.append(
            FinalSkill(
                skill_id=req.skill_id,
                importance=req.importance,
                group=group,
                evidence_id=evidence_id,
                alternative_id=v.alternative_id
                if v and group == "covered_by_alternative"
                else None,
                via=req.via,
                status=req.status,
                confidence=req.confidence,
            )
        )

    # 2. an alternative must be another requirement that ended matched
    matched = {f.skill_id for f in final if f.group == "matched"}
    by_id = {r.skill_id: r for r in requirements}
    for i, f in enumerate(final):
        if f.group != "covered_by_alternative":
            continue
        req = by_id[f.skill_id]
        why: Why | None = None
        if f.alternative_id not in matched or f.alternative_id == f.skill_id:
            why = "alternative_not_matched"
        elif by_id[f.alternative_id].raw_text != req.raw_text:
            why = "alternative_not_same_line"
        if why is None:
            continue
        corrections.append(Correction(skill_id=f.skill_id, why=why, given=f.alternative_id))
        final[i] = f.model_copy(
            update={
                "group": req.rules_group,
                "alternative_id": None,
                "evidence_id": req.rules_evidence(),
            }
        )

    # 3. the category
    category = answer.category
    if category == "strong":
        required = [f for f in final if f.importance == "required"]
        required_ok = bool(required) and all(  # with none, nothing says what the job needs
            f.group in ("matched", "covered_by_alternative") for f in required
        )
        any_matched = any(f.group == "matched" for f in final)
        if not (required_ok and any_matched and answer.level_fits != "no"):
            category = "partial"
            corrections.append(Correction(skill_id=None, why="category_capped", given="strong"))
    return final, category, corrections


def rules_result(rules: MatchResult, context: Mapping[str, JsonValue]) -> dict[str, JsonValue]:
    """The same shape as the agent's result, from the rules alone: used when the agent
    failed. No sentences: the explanation is the rules' codes (`rules_explanation`)."""
    final = [
        FinalSkill(
            skill_id=r.skill_id,
            importance=r.importance,
            group=r.rules_group,
            evidence_id=r.rules_evidence(),
            via=r.via,
            status=r.status,
            confidence=r.confidence,
        )
        for r in _requirements(context)
    ]
    return {
        "category": rules.category,
        "level_fits": "unknown",
        "skills": [s.model_dump(mode="json") for s in final],
        "headline": None,
        "explanation": None,
        "next_step": None,
        "corrections": [],
        "explained_by": "rules",
        "rules_explanation": [e.model_dump(mode="json") for e in rules.details.explanation],
    }
