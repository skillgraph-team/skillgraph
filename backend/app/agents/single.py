"""The single agent (M8.5, System B): one agent does, for one posting and in one answer,
the four jobs System C gives to four specialists: read the posting's requirements,
re-check the weakest evidence, match and explain, and suggest next steps.

    context = single_context(title=..., text=..., requirements=rules_reading, skills=...,
                             parents=..., catalogue=..., language="fr")
    runner = single_runner(llm, title=..., text=..., requirements=rules_reading,
                           skills=..., parents=..., catalogue=...)   # task "find_internship_match"
    runner(message)   # SingleResult as JSON: requirements, rechecked, match, recommendations

What makes the comparison with System C fair (D-037):
- **Same instructions.** The prompt is a short header
  (`docs/design/prompts/single_agent.prompt.txt`) followed by the four specialists'
  prompts, unchanged (`SINGLE_PROMPT`).
- **Same information.** The context is what the specialists get, together: the posting
  and the skill list (Opportunity Agent), the rules' reading of the posting with each
  requirement's group and evidence, and the background (Matching Agent), the profile
  with every piece of evidence for its weak skills (Evidence Agent), and candidate
  resources per skill (Development Agent). No tools: System C's agents use none either.
- **Same checks.** `check_single` passes each part of the answer through the
  specialists' own checks, in the same order as System C's workflow:
  1. requirements: `check_requirements` (quotes in the posting, areas named). If no
     skill is left, the rules' reading is used (`requirements_by: "rules"`), as when
     System C's Opportunity Agent fails;
  2. re-checks: only skills of the profile that are weak (unverified or low confidence)
     and asked for as required, at most `MAX_RECHECKS`; `judge_skill` lowers judgements
     and the evidence rules compute the new status, as for System C's re-check;
  3. match: the rules compare again with the answer's requirements and the re-checked
     skills, then `check_answer` (never above the rules' group, category capped);
  4. next steps: the gap analysis (M8.1) of that match, then `check_recommendations`
     (resource ids only from the ones offered for that gap; a gap left out gets the
     rules' recommendation).

A failed answer (invalid after its repair and retries) is handled by the workflow
(app/services/single_agent_workflow.py): the posting gets the rules' result for every
part, like System C's fallbacks. No database here.
"""

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field, JsonValue

from app.agents.development import (
    DEVELOPMENT_PROMPT,
    MAX_GAPS,
    RESOURCES_PER_GAP,
    DevelopmentAnswer,
    FinalRecommendation,
    Recommendation,
    check_recommendations,
    context_gaps,
    development_context,
    rules_recommendations,
)
from app.agents.evidence import EVIDENCE_PROMPT, EvidenceItem, LinkJudgement, judge_skill
from app.agents.matching import (
    EVIDENCE_PER_SKILL,
    MATCHING_PROMPT,
    FinalSkill,
    MatchingAnswer,
    MatchSkill,
    background_of,
    check_answer,
    context_requirements,
    matching_context,
    rules_result,
    strongest_first,
)
from app.agents.opportunity import OPPORTUNITY_PROMPT, check_requirements
from app.agents.profile import SkillCatalogue
from app.agents.runtime.definition import AgentDefinition
from app.agents.runtime.loop import run_agent
from app.agents.runtime.messages import AgentMessage
from app.agents.runtime.orchestrator import Runner
from app.agents.runtime.refs import SkillRef
from app.db.values import Confidence, Language, Status
from app.llm.client import LLMClient
from app.opportunities.requirements import PostingRequirements
from app.skills.gaps import Gap, analyse_gaps
from app.skills.posting_match import MatchResult, ProfileSkill, match_posting
from app.skills.resources import Resource, read_resources, resources_for

PROMPT_FILE = (
    Path(__file__).resolve().parents[3] / "docs" / "design" / "prompts" / "single_agent.prompt.txt"
)
SINGLE_PROMPT = "\n\n".join(
    [
        PROMPT_FILE.read_text(encoding="utf-8"),
        'PART 1 · READ THE POSTING (answer field "requirements")\n' + OPPORTUNITY_PROMPT,
        'PART 2 · RE-CHECK THE EVIDENCE (answer field "rechecks")\n' + EVIDENCE_PROMPT,
        'PART 3 · MATCH AND EXPLAIN (answer field "match")\n' + MATCHING_PROMPT,
        'PART 4 · NEXT STEPS (answer field "recommendations")\n' + DEVELOPMENT_PROMPT,
    ]
)
"""The header, then the four specialists' prompts unchanged. Change them in their files."""

MAX_RECHECKS = 5
"""As System C (app/services/matching_workflow.py)."""
TASK = "find_internship_match"


class SkillRecheck(BaseModel):
    skill_id: SkillRef
    judgements: list[LinkJudgement]


class SingleAnswer(BaseModel):
    requirements: PostingRequirements
    rechecks: list[SkillRecheck] = Field(default_factory=list, max_length=20)
    match: MatchingAnswer
    recommendations: list[Recommendation] = Field(default_factory=list, max_length=20)


SINGLE_AGENT = AgentDefinition(
    name="single_agent",
    instructions=SINGLE_PROMPT,
    answer_model=SingleAnswer,
    max_steps=3,  # an answer, and up to two corrections of unknown ids
)


class SingleRecheck(BaseModel):
    skill_id: str
    before_status: Status
    before_confidence: Confidence
    after_status: Status
    after_confidence: Confidence


class SingleResult(BaseModel):
    """The checked answer for one posting: the same pieces System C's workflow produces."""

    requirements: PostingRequirements
    requirements_by: Literal["single_agent", "rules"]
    rechecked: list[SingleRecheck]
    ignored_rechecks: list[str]
    """Skills the answer re-checked that weren't weak required skills of the profile."""
    match: dict[str, Any]
    """Same shape as the Matching Agent's result (`explained_by: "agent"`)."""
    score: float | None
    """The rules' score after the re-checks, as System C."""
    gaps: list[Gap]
    recommendations: list[FinalRecommendation]
    recommendation_corrections: list[dict[str, Any]]


# --- context -------------------------------------------------------------------------------


def is_weak(skill: MatchSkill) -> bool:
    return skill.status == "unverified" or skill.confidence == "low"


def single_context(
    *,
    title: str,
    text: str,
    requirements: PostingRequirements,
    skills: Sequence[MatchSkill],
    parents: Mapping[str, set[str]],
    catalogue: SkillCatalogue,
    language: Language,
    resources: Sequence[Resource] | None = None,
) -> dict[str, JsonValue]:
    """`requirements`: the rules' reading of the posting (System B doesn't use System C's)."""
    by_id = {s.skill_id: s for s in skills}
    every = resources if resources is not None else read_resources()
    rules = _compare(by_id, requirements, parents)
    context = matching_context(
        title=title,
        text=text,
        rules=rules,
        requirements=requirements,
        skills=by_id,
        catalogue=catalogue,
        background=background_of(list(skills)),
    )
    profile: list[JsonValue] = []
    for s in skills:
        pieces = s.evidence if is_weak(s) else strongest_first(s.evidence)[:EVIDENCE_PER_SKILL]
        profile.append(
            {
                "skill_id": s.skill_id,
                "status": s.status,
                "confidence": s.confidence,
                "evidence": [e.model_dump(mode="json") for e in pieces],
            }
        )
    offered: dict[str, JsonValue] = {}
    for req in requirements.skills:
        found = resources_for(req.skill_id, every, language=language, limit=RESOURCES_PER_GAP)
        offered[req.skill_id] = [
            {"resource_id": r.id, "title": r.title, "type": r.type, "language": r.language}
            for r in found
        ]
    skill_list: list[JsonValue] = [f"{s.id}: {s.name_en}" for s in catalogue.skills.values()]
    return context | {"skill_list": skill_list, "profile": profile, "resources": offered}


# --- running and checking -------------------------------------------------------------------


def single_runner(
    llm: LLMClient,
    *,
    title: str,
    text: str,
    requirements: PostingRequirements,
    skills: Sequence[MatchSkill],
    parents: Mapping[str, set[str]],
    catalogue: SkillCatalogue,
    resources: Sequence[Resource] | None = None,
) -> Runner:
    """Runs the agent on one posting (its context from `single_context`) and returns the
    checked `SingleResult` as JSON."""
    every = list(resources) if resources is not None else read_resources()
    known = {
        "skill": list(catalogue.skills),
        "evidence": [e.evidence_id for s in skills for e in s.evidence],
    }

    def run(message: AgentMessage) -> dict[str, JsonValue]:
        result = run_agent(
            SINGLE_AGENT,
            task=message.task,
            context=message.context,
            language=message.language,
            llm=llm,
            known_refs=known,
        )
        checked = check_single(
            result.answer,
            title=title,
            text=text,
            rules_requirements=requirements,
            skills=skills,
            parents=parents,
            catalogue=catalogue,
            language=message.language,
            resources=every,
        )
        return checked.model_dump(mode="json")

    return run


def check_single(
    answer: SingleAnswer,
    *,
    title: str,
    text: str,
    rules_requirements: PostingRequirements,
    skills: Sequence[MatchSkill],
    parents: Mapping[str, set[str]],
    catalogue: SkillCatalogue,
    language: Language,
    resources: Sequence[Resource],
) -> SingleResult:
    """Steps 1-4 of the module docstring."""
    # 1. requirements
    kept, _ = check_requirements(answer.requirements, text=text, catalogue=catalogue)
    requirements_by: Literal["single_agent", "rules"] = "single_agent"
    if not kept.skills:
        kept, requirements_by = rules_requirements, "rules"

    # 2. re-checks: weak skills the posting requires (or that cover a required skill)
    by_id = {s.skill_id: s for s in skills}
    first = _compare(by_id, kept, parents)
    allowed: list[str] = []
    for m in first.details.to_strengthen:
        target = m.via or m.skill_id
        if m.importance == "required" and target not in allowed and by_id[target].evidence:
            allowed.append(target)
    allowed = allowed[:MAX_RECHECKS]
    rechecked: list[SingleRecheck] = []
    ignored: list[str] = []
    done: set[str] = set()
    for recheck in answer.rechecks:
        if recheck.skill_id not in allowed or recheck.skill_id in done:
            ignored.append(recheck.skill_id)
            continue
        done.add(recheck.skill_id)
        old = by_id[recheck.skill_id]
        evidence = [EvidenceItem.model_validate(e.model_dump()) for e in old.evidence]
        _, _, computed = judge_skill(recheck.judgements, evidence)
        rechecked.append(
            SingleRecheck(
                skill_id=old.skill_id,
                before_status=old.status,
                before_confidence=old.confidence,
                after_status=computed.status,
                after_confidence=computed.confidence,
            )
        )
        by_id[old.skill_id] = old.model_copy(
            update={"status": computed.status, "confidence": computed.confidence}
        )

    # 3. match: the rules again with the re-checked skills, then the Matching Agent's checks
    rules = _compare(by_id, kept, parents) if rechecked else first
    context = matching_context(
        title=title,
        text=text,
        rules=rules,
        requirements=kept,
        skills=by_id,
        catalogue=catalogue,
        background=background_of(list(by_id.values())),
    )
    final, category, corrections = check_answer(answer.match, context_requirements(context))
    match = {
        "category": category,
        "level_fits": answer.match.level_fits,
        "skills": [s.model_dump(mode="json") for s in final],
        "headline": answer.match.headline,
        "explanation": answer.match.explanation,
        "next_step": answer.match.next_step,
        "corrections": [c.model_dump(mode="json") for c in corrections],
        "explained_by": "agent",
    }

    # 4. next steps for the match's gaps
    gaps = gap_list(final, kept)
    recommendations: list[FinalRecommendation] = []
    rec_corrections: list[dict[str, Any]] = []
    if gaps:
        dev = development_context(
            title=title,
            gaps=gaps,
            catalogue=catalogue,
            language=language,
            evidence_quotes={e.evidence_id: e.quote for s in skills for e in s.evidence},
            resources=resources,
        )
        offered = DevelopmentAnswer(recommendations=answer.recommendations[:MAX_GAPS])
        by_resource = {r.id: r for r in resources}
        recommendations, fixes = check_recommendations(offered, context_gaps(dev), by_resource)
        rec_corrections = [c.model_dump(mode="json") for c in fixes]
    return SingleResult(
        requirements=kept,
        requirements_by=requirements_by,
        rechecked=rechecked,
        ignored_rechecks=ignored,
        match=match,
        score=rules.score,
        gaps=gaps,
        recommendations=recommendations,
        recommendation_corrections=rec_corrections,
    )


def gap_list(final: Sequence[FinalSkill], requirements: PostingRequirements) -> list[Gap]:
    raw_text = {r.skill_id: r.raw_text for r in requirements.skills}
    return analyse_gaps(list(final), raw_text=raw_text).gaps()


def _compare(
    by_id: Mapping[str, MatchSkill],
    requirements: PostingRequirements,
    parents: Mapping[str, set[str]],
) -> MatchResult:
    profile = [
        ProfileSkill(skill_id=s.skill_id, status=s.status, confidence=s.confidence)
        for s in by_id.values()
    ]
    return match_posting(profile, requirements, parents=parents)


def rules_single_result(
    *,
    title: str,
    text: str,
    rules_requirements: PostingRequirements,
    skills: Sequence[MatchSkill],
    parents: Mapping[str, set[str]],
    catalogue: SkillCatalogue,
    language: Language,
    resources: Sequence[Resource],
) -> SingleResult:
    """Every part from the rules, no sentences: the fallback when the agent failed, like
    System C's fallbacks (rules' requirements, `rules_result`, `rules_recommendations`)."""
    by_id = {s.skill_id: s for s in skills}
    rules = _compare(by_id, rules_requirements, parents)
    context = matching_context(
        title=title,
        text=text,
        rules=rules,
        requirements=rules_requirements,
        skills=by_id,
        catalogue=catalogue,
        background=background_of(list(skills)),
    )
    match = rules_result(rules, context)
    final = [FinalSkill.model_validate(s) for s in match["skills"]]  # type: ignore[union-attr]
    gaps = gap_list(final, rules_requirements)
    recommendations: list[FinalRecommendation] = []
    if gaps:
        dev = development_context(
            title=title, gaps=gaps, catalogue=catalogue, language=language, resources=resources
        )
        given = rules_recommendations(dev, resources)["recommendations"]
        recommendations = [FinalRecommendation.model_validate(r) for r in given]  # type: ignore[union-attr]
    return SingleResult(
        requirements=rules_requirements,
        requirements_by="rules",
        rechecked=[],
        ignored_rechecks=[],
        match=match,
        score=rules.score,
        gaps=gaps,
        recommendations=recommendations,
        recommendation_corrections=[],
    )
