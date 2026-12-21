"""The Training Agent (M15.4): turns a cohort's aggregate gaps into prioritized training
suggestions for its institution, each citing the figures behind it.

    context = training_context(analytics, resources, language)   # task "suggest_training"
    training_runner(llm)(message)
    # {"suggestions": [{"skill_id", "priority", "suggestion", "why", "figures",
    #   "resources": [...], "written_by"}], "corrections": [...]}

How it works, step by step:
1. `training_context` reads **only the protected aggregates** of cohort analytics
   (M15.3, `Analytics`): the students total and, per gap skill summed over the chosen
   postings, students missing it or with it to strengthen (None, "fewer than 10", stays
   None). Never a profile, a person or a quote. The `MAX_GAPS` most frequent gaps get
   candidate resources from `data/resources.csv` as ids, never links.
2. The agent (prompt: `docs/design/prompts/training_agent.prompt.txt`) answers with up to
   5 suggestions: skill id, suggestion, why, resource ids. The answer model refuses a
   link or web address, or too many words; the loop refuses an unknown skill id.
3. `check_training` (the guardrail):
   - **figures:** every number in `why` must be one of that gap's shown figures, the
     students total or the threshold 10 ("fewer than 10"), Arabic-Indic digits read as
     digits, and there must be at least one; otherwise the sentences are dropped
     (`figure_not_in_data` / `figure_not_cited`) and the rules' version stands: the
     figures and resources, no sentences;
   - a resource id not offered for that gap is dropped (`resource_not_offered`), the
     rest replaced by the list's own title and url;
   - a skill suggested twice keeps the first.
4. `rules_training` gives the rules' version for every gap: the fallback when the agent
   fails.

No tools and no database: a service builds the context and returns the result.
"""

import re
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Literal, Self

from pydantic import BaseModel, Field, JsonValue, model_validator

from app.agents.development import LINK, ChosenResource
from app.agents.runtime.definition import AgentDefinition
from app.agents.runtime.loop import run_agent
from app.agents.runtime.messages import AgentMessage
from app.agents.runtime.orchestrator import Runner
from app.agents.runtime.refs import SkillRef
from app.analytics.protection import MIN_GROUP
from app.db.values import Language
from app.llm.client import LLMClient
from app.skills.resources import Resource, read_resources, resources_for

PROMPT_FILE = (
    Path(__file__).resolve().parents[3]
    / "docs"
    / "design"
    / "prompts"
    / "training_agent.prompt.txt"
)
TRAINING_PROMPT = PROMPT_FILE.read_text(encoding="utf-8")
"""The prompt, as is. Change it there, not here."""

MAX_GAPS = 8
"""Gaps given to the agent: the most frequent ones."""
MAX_SUGGESTIONS = 5
RESOURCES_PER_GAP = 4
MAX_RESOURCES = 3
WORD_LIMITS = {"suggestion": 60, "why": 40}
_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
_NUMBER = re.compile(r"\d+")

Why = Literal["figure_not_cited", "figure_not_in_data", "resource_not_offered"]


def text_problems(text: str, field: str) -> list[str]:
    problems = []
    words = len(text.split())
    if words > WORD_LIMITS[field]:
        problems.append(f"{field} has {words} words; at most {WORD_LIMITS[field]}")
    if LINK.search(text):
        problems.append(f"{field} contains a link or web address; choose resource ids instead")
    return problems


class Suggestion(BaseModel):
    skill_id: SkillRef
    suggestion: str = Field(min_length=1, max_length=600)
    why: str = Field(min_length=1, max_length=400)
    resource_ids: list[str] = Field(default_factory=list, max_length=6)

    @model_validator(mode="after")
    def _wording(self) -> Self:
        problems = text_problems(self.suggestion, "suggestion") + text_problems(self.why, "why")
        if problems:
            raise ValueError("; ".join(problems))
        return self


class TrainingAnswer(BaseModel):
    suggestions: list[Suggestion] = Field(max_length=MAX_SUGGESTIONS)


TRAINING_AGENT = AgentDefinition(
    name="training",
    instructions=TRAINING_PROMPT,
    answer_model=TrainingAnswer,
    max_steps=3,  # an answer, and up to two corrections of unknown ids
)


class GapFigures(BaseModel):
    """One gap as the context gives it: aggregates only."""

    skill_id: str
    name: str
    missing: int | None
    to_strengthen: int | None
    postings_asking: int


class FinalSuggestion(BaseModel):
    skill_id: str
    priority: int
    suggestion: str | None
    why: str | None
    figures: GapFigures
    resources: list[ChosenResource]
    written_by: Literal["agent", "rules"]


class Correction(BaseModel):
    skill_id: str
    why: Why
    given: str | None = None


def training_context(
    students: int | None,
    postings: Sequence[str],
    gaps: Sequence[GapFigures],
    *,
    language: Language,
    resources: Sequence[Resource] | None = None,
) -> dict[str, JsonValue]:
    """`gaps`: already protected (None below 10), most frequent first."""
    listed = resources if resources is not None else read_resources()
    return {
        "students": students,
        "postings": list(postings),
        "gaps": [
            {
                **gap.model_dump(),
                "resources": [
                    {"resource_id": r.id, "title": r.title, "type": r.type, "language": r.language}
                    for r in resources_for(
                        gap.skill_id, listed, language=language, limit=RESOURCES_PER_GAP
                    )
                ],
            }
            for gap in gaps[:MAX_GAPS]
        ],
    }


def training_runner(llm: LLMClient, resources: Sequence[Resource] | None = None) -> Runner:
    listed = resources if resources is not None else read_resources()

    def run(message: AgentMessage) -> dict[str, JsonValue]:
        gaps = _gaps(message.context)
        result = run_agent(
            TRAINING_AGENT,
            task=message.task,
            context=message.context,
            language=message.language,
            llm=llm,
            known_refs={"skill": [g.skill_id for g in gaps]},
        )
        final, corrections = check_training(
            result.answer, message.context, listed, language=message.language
        )
        return {
            "suggestions": [s.model_dump(mode="json") for s in final],
            "corrections": [c.model_dump(mode="json") for c in corrections],
        }

    return run


def check_training(
    answer: TrainingAnswer,
    context: Mapping[str, JsonValue],
    resources: Sequence[Resource],
    *,
    language: Language,
) -> tuple[list[FinalSuggestion], list[Correction]]:
    gaps = {g.skill_id: g for g in _gaps(context)}
    students = context.get("students")
    offered = _offered(context)
    by_id = {r.id: r for r in resources}
    final: list[FinalSuggestion] = []
    corrections: list[Correction] = []
    seen: set[str] = set()
    for s in answer.suggestions:
        if s.skill_id in seen or s.skill_id not in gaps:
            continue
        seen.add(s.skill_id)
        gap = gaps[s.skill_id]
        allowed = {str(n) for n in (gap.missing, gap.to_strengthen, students) if isinstance(n, int)}
        allowed.add(str(gap.postings_asking))
        allowed.add(str(MIN_GROUP))  # "fewer than 10": the threshold, not a figure
        cited = set(_NUMBER.findall(s.why.translate(_DIGITS)))
        problem: Why | None = None
        if not cited:
            problem = "figure_not_cited"
        elif not cited <= allowed:
            problem = "figure_not_in_data"
        if problem:
            corrections.append(Correction(skill_id=s.skill_id, why=problem, given=s.why))
        chosen: list[ChosenResource] = []
        for rid in dict.fromkeys(s.resource_ids):  # the same resource named twice: once
            if rid not in offered.get(s.skill_id, set()) or rid not in by_id:
                corrections.append(
                    Correction(skill_id=s.skill_id, why="resource_not_offered", given=rid)
                )
                continue
            if len(chosen) < MAX_RESOURCES:
                chosen.append(_chosen(by_id[rid]))
        if problem:
            final.append(_rules_one(gap, len(final) + 1, resources, language))
            continue
        final.append(
            FinalSuggestion(
                skill_id=s.skill_id, priority=len(final) + 1, suggestion=s.suggestion,
                why=s.why, figures=gap, resources=chosen, written_by="agent",
            )
        )  # fmt: skip
    return final, corrections


def rules_training(
    context: Mapping[str, JsonValue], resources: Sequence[Resource], *, language: Language
) -> list[FinalSuggestion]:
    return [
        _rules_one(gap, n, resources, language)
        for n, gap in enumerate(_gaps(context)[:MAX_SUGGESTIONS], start=1)
    ]


def _rules_one(
    gap: GapFigures, priority: int, resources: Sequence[Resource], language: Language
) -> FinalSuggestion:
    picked = resources_for(gap.skill_id, resources, language=language, limit=MAX_RESOURCES)
    return FinalSuggestion(
        skill_id=gap.skill_id, priority=priority, suggestion=None, why=None, figures=gap,
        resources=[_chosen(r) for r in picked], written_by="rules",
    )  # fmt: skip


def _offered(context: Mapping[str, JsonValue]) -> dict[str, set[str]]:
    """Each gap's candidate resource ids, as the context offered them."""
    out: dict[str, set[str]] = {}
    gaps = context.get("gaps")
    for gap in gaps if isinstance(gaps, list) else []:
        if not isinstance(gap, dict):
            continue
        listed = gap.get("resources")
        out[str(gap.get("skill_id"))] = {
            str(r.get("resource_id"))
            for r in (listed if isinstance(listed, list) else [])
            if isinstance(r, dict)
        }
    return out


def _chosen(r: Resource) -> ChosenResource:
    return ChosenResource(id=r.id, title=r.title, url=r.url, type=r.type, language=r.language)


def _gaps(context: Mapping[str, JsonValue]) -> list[GapFigures]:
    raw = context.get("gaps") or []
    assert isinstance(raw, list)
    return [
        GapFigures.model_validate({k: v for k, v in g.items() if k != "resources"})  # type: ignore[union-attr]
        for g in raw
    ]
