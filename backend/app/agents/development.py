"""The Development Agent (M8.2, System C): turns a match's gaps (app/skills/gaps.py) into
concrete next steps, one recommendation per gap: a small project that would prove the
skill, how to show it, and learning resources from SkillGraph's checked list.

    context = development_context(title, gaps, catalogue, language)   # task "suggest_next_steps"
    development_runner(llm)(message)
    # {"recommendations": [{"skill_id", "priority", ..., "project_idea", "how_to_show",
    #   "resources": [{"id", "title", "url", ...}], "written_by": "agent"}], "corrections": [...]}

How it works, step by step:
1. `development_context` takes the most important gaps (at most `MAX_GAPS`, required
   first, as `gaps()` orders them). For each: its name, importance, kind (missing or
   weak), the posting's words, and its candidate resources from `data/resources.csv`
   (`resources_for`: free first, the user's language first), each with an id ("r12"),
   a title, a type and a language. **Never a link.**
2. The agent (prompt: `docs/design/prompts/development_agent.prompt.txt`) answers with,
   per gap, a project idea, how to show it, and resource ids. The answer model refuses
   any text with a link or web address (`LINK`), a phrase from the guidelines' avoid list
   (match-explanations.md §5), or too many words; the LLM client sends it back once to
   be fixed. The loop refuses a skill id that isn't one of the gaps (M5.2).
3. `check_recommendations` (the guardrail):
   - a resource id that isn't one of **that gap's** candidates is dropped
     (`resource_not_offered`): links can only come from the list, through the ids;
   - each kept id is replaced by the list's own title and url;
   - a gap recommended twice keeps the first;
   - a gap with no recommendation gets one from the rules: its resources, no sentences
     (`written_by: "rules"`, `not_given`), so every required gap has a next step.
4. `rules_recommendations` gives that for every gap: the fallback when the agent fails.

No tools and no database: everything comes in the context, and a service saves the
result (M8.3).
"""

import re
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Literal, Self

from pydantic import BaseModel, Field, JsonValue, model_validator

from app.agents.matching import AVOID, QUOTED
from app.agents.profile import SkillCatalogue
from app.agents.runtime.definition import AgentDefinition
from app.agents.runtime.loop import run_agent
from app.agents.runtime.messages import AgentMessage
from app.agents.runtime.orchestrator import Runner
from app.agents.runtime.refs import SkillRef
from app.db.values import Language
from app.llm.client import LLMClient
from app.skills.gaps import Gap
from app.skills.resources import Resource, read_resources, resources_for

PROMPT_FILE = (
    Path(__file__).resolve().parents[3]
    / "docs"
    / "design"
    / "prompts"
    / "development_agent.prompt.txt"
)
DEVELOPMENT_PROMPT = PROMPT_FILE.read_text(encoding="utf-8")
"""The prompt, as is. Change it there, not here."""

MAX_GAPS = 5
"""Gaps given to the agent: the most important ones (required first)."""
RESOURCES_PER_GAP = 4
"""Candidate resources offered per gap."""
MAX_RESOURCES = 3
"""Resources kept per recommendation."""
WORD_LIMITS = {"project_idea": 60, "how_to_show": 40}
LINK = re.compile(r"https?://|www\.|\b[a-z0-9-]+\.(?:com|org|io|fr|dev|edu|gov|co)\b")
"""A link, a web address or a domain name ("example.com"). Case-sensitive on purpose, so
skill names such as "ASP.NET" or "Node.JS" aren't taken for one."""

Why = Literal["resource_not_offered", "not_given"]


def text_problems(text: str, field: str) -> list[str]:
    """What breaks the rules in one text field. Quoted text isn't checked for wording,
    but a link is refused anywhere."""
    problems = []
    words = len(text.split())
    if words > WORD_LIMITS[field]:
        problems.append(f"{field} has {words} words; at most {WORD_LIMITS[field]}")
    if LINK.search(text):
        problems.append(f"{field} contains a link or web address; choose resource ids instead")
    plain = QUOTED.sub(" ", text).lower().replace("’", "'")
    problems += [f'{field} uses "{p}"' for p in AVOID if p in plain]
    return problems


class Recommendation(BaseModel):
    skill_id: SkillRef
    project_idea: str = Field(min_length=1, max_length=600)
    how_to_show: str = Field(min_length=1, max_length=400)
    resource_ids: list[str] = Field(default_factory=list, max_length=6)

    @model_validator(mode="after")
    def _wording(self) -> Self:
        problems = text_problems(self.project_idea, "project_idea") + text_problems(
            self.how_to_show, "how_to_show"
        )
        if problems:
            raise ValueError("; ".join(problems))
        return self


class DevelopmentAnswer(BaseModel):
    recommendations: list[Recommendation]


DEVELOPMENT_AGENT = AgentDefinition(
    name="development",
    instructions=DEVELOPMENT_PROMPT,
    answer_model=DevelopmentAnswer,
    max_steps=3,  # an answer, and up to two corrections of unknown ids
)


class ChosenResource(BaseModel):
    """A resource as the result gives it: copied from the list, never from the agent."""

    id: str
    title: str
    url: str
    type: str
    language: str


class FinalRecommendation(BaseModel):
    skill_id: str
    priority: int
    importance: str
    kind: str
    """`missing` or `weak`, from the gap."""
    project_idea: str | None
    how_to_show: str | None
    resources: list[ChosenResource]
    written_by: Literal["agent", "rules"]


class Correction(BaseModel):
    skill_id: str
    why: Why
    given: str | None = None


# --- context -------------------------------------------------------------------------------


def development_context(
    *,
    title: str,
    gaps: Sequence[Gap],
    catalogue: SkillCatalogue,
    language: Language,
    evidence_quotes: Mapping[str, str] | None = None,
    resources: Sequence[Resource] | None = None,
) -> dict[str, JsonValue]:
    """`gaps` in priority order (`GapAnalysis.gaps()`); `evidence_quotes`: evidence id →
    quote, for the weak gaps' evidence."""
    every = resources if resources is not None else read_resources()
    quotes = evidence_quotes or {}
    items: list[JsonValue] = []
    for gap in list(gaps)[:MAX_GAPS]:
        skill = catalogue.skills.get(gap.skill_id)
        offered = resources_for(gap.skill_id, every, language=language, limit=RESOURCES_PER_GAP)
        items.append(
            {
                "skill_id": gap.skill_id,
                "name": skill.name_en if skill else gap.skill_id,
                "priority": gap.priority,
                "importance": gap.importance,
                "kind": gap.kind,
                "raw_text": gap.raw_text,
                "status": gap.status,
                "evidence_quote": quotes.get(gap.evidence_id or ""),
                "resources": [
                    {"resource_id": r.id, "title": r.title, "type": r.type, "language": r.language}
                    for r in offered
                ],
            }
        )
    return {"posting": {"title": title}, "gaps": items}


class _ContextGap(BaseModel):
    skill_id: str
    priority: int
    importance: str
    kind: str
    resources: list[dict[str, str]]


def context_gaps(context: Mapping[str, JsonValue]) -> list[_ContextGap]:
    """The gaps of a `development_context`, as `check_recommendations` needs them (M8.5)."""
    return _gaps(context)


def _gaps(context: Mapping[str, JsonValue]) -> list[_ContextGap]:
    raw = context["gaps"]
    assert isinstance(raw, list), "context must come from development_context()"
    return [_ContextGap.model_validate(g) for g in raw]


# --- running and checking -------------------------------------------------------------------


def development_runner(llm: LLMClient, resources: Sequence[Resource] | None = None) -> Runner:
    """Runs the agent on the message's gaps and returns the checked recommendations."""
    by_id = {r.id: r for r in (resources if resources is not None else read_resources())}

    def run(message: AgentMessage) -> dict[str, JsonValue]:
        gaps = _gaps(message.context)
        result = run_agent(
            DEVELOPMENT_AGENT,
            task=message.task,
            context=message.context,
            language=message.language,
            llm=llm,
            known_refs={"skill": [g.skill_id for g in gaps]},
        )
        final, corrections = check_recommendations(result.answer, gaps, by_id)
        return {
            "recommendations": [r.model_dump(mode="json") for r in final],
            "corrections": [c.model_dump(mode="json") for c in corrections],
        }

    return run


def check_recommendations(
    answer: DevelopmentAnswer, gaps: Sequence[_ContextGap], resources: Mapping[str, Resource]
) -> tuple[list[FinalRecommendation], list[Correction]]:
    """One recommendation per gap, in the gaps' order (see step 3 above)."""
    given: dict[str, Recommendation] = {}
    for r in answer.recommendations:
        given.setdefault(r.skill_id, r)
    final: list[FinalRecommendation] = []
    corrections: list[Correction] = []
    for gap in gaps:
        offered = [r["resource_id"] for r in gap.resources]
        rec = given.get(gap.skill_id)
        if rec is None:
            corrections.append(Correction(skill_id=gap.skill_id, why="not_given"))
            final.append(_from_rules(gap, offered, resources))
            continue
        kept: list[str] = []
        for resource_id in rec.resource_ids:
            if resource_id not in offered:
                corrections.append(
                    Correction(skill_id=gap.skill_id, why="resource_not_offered", given=resource_id)
                )
            elif resource_id not in kept:
                kept.append(resource_id)
        final.append(
            FinalRecommendation(
                skill_id=gap.skill_id,
                priority=gap.priority,
                importance=gap.importance,
                kind=gap.kind,
                project_idea=rec.project_idea,
                how_to_show=rec.how_to_show,
                resources=[_chosen(resources[i]) for i in kept[:MAX_RESOURCES]],
                written_by="agent",
            )
        )
    return final, corrections


def rules_recommendations(
    context: Mapping[str, JsonValue], resources: Sequence[Resource] | None = None
) -> dict[str, JsonValue]:
    """Every gap's resources, no sentences: used when the agent failed."""
    by_id = {r.id: r for r in (resources if resources is not None else read_resources())}
    final = [_from_rules(g, [r["resource_id"] for r in g.resources], by_id) for g in _gaps(context)]
    return {"recommendations": [r.model_dump(mode="json") for r in final], "corrections": []}


def _from_rules(
    gap: _ContextGap, offered: list[str], resources: Mapping[str, Resource]
) -> FinalRecommendation:
    return FinalRecommendation(
        skill_id=gap.skill_id,
        priority=gap.priority,
        importance=gap.importance,
        kind=gap.kind,
        project_idea=None,
        how_to_show=None,
        resources=[_chosen(resources[i]) for i in offered[:MAX_RESOURCES]],
        written_by="rules",
    )


def _chosen(r: Resource) -> ChosenResource:
    return ChosenResource(id=r.id, title=r.title, url=r.url, type=r.type, language=r.language)
