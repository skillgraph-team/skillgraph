"""The Assessment Agent (M11.9): drafts new self-test questions for one skill and one
difficulty, in English and French, in the question bank's format (M11.3). A person
approves each draft before it can ever be drawn (app/services/question_drafts.py).

    context = assessment_context(skill, difficulty, count, existing)   # task "draft_questions"
    assessment_runner(llm)(message)
    # {"drafts": [{"difficulty", "answer", "en": {...}, "fr": {...}}], "corrections": [...]}

How it works, step by step:
1. `assessment_context` gives the skill's names, the difficulty, how many to draft and
   the prompts the skill already has (so the agent can avoid them).
2. The agent (prompt: `docs/design/prompts/assessment_agent.prompt.txt`) answers. The
   answer model refuses, and the LLM client sends back once to be fixed, any question
   that breaks the bank's content rules (`content_problems`: both languages, 2-6 distinct
   options in the same order, exactly one right option, no "all of the above", a
   translated explanation), or that contains a link.
3. `check_drafts` (the guardrail) drops, with a reason code:
   - a draft at another difficulty than asked (`wrong_difficulty`);
   - a near-duplicate of an existing question or of an earlier draft in the same answer,
     in either language (`near_duplicate`, similarity ≥ `DUPLICATE_SIMILARITY`).
   It keeps at most `count` drafts.

No tools and no database: everything comes in the context, and a service saves the
drafts as `pending` (agents never write to the database).
"""

from collections.abc import Sequence
from difflib import SequenceMatcher
from pathlib import Path
from typing import Literal, Self

from pydantic import BaseModel, Field, JsonValue, model_validator

from app.agents.development import LINK
from app.agents.runtime.definition import AgentDefinition
from app.agents.runtime.loop import run_agent
from app.agents.runtime.messages import AgentMessage
from app.agents.runtime.orchestrator import Runner
from app.assessments.bank import Version, content_problems
from app.db.values import QuestionDifficulty
from app.llm.client import LLMClient

PROMPT_FILE = (
    Path(__file__).resolve().parents[3]
    / "docs"
    / "design"
    / "prompts"
    / "assessment_agent.prompt.txt"
)
ASSESSMENT_PROMPT = PROMPT_FILE.read_text(encoding="utf-8")
"""The prompt, as is. Change it there, not here."""

MAX_DRAFTS = 10
"""Questions drafted per request, at most."""
MAX_EXISTING = 60
"""Existing prompts shown to the agent, at most (the most recent are enough to steer it)."""
DUPLICATE_SIMILARITY = 0.8
"""Two prompts at least this similar (difflib ratio, after lowercasing and joining
spaces) count as the same question."""

Why = Literal["wrong_difficulty", "near_duplicate"]


class DraftQuestion(BaseModel):
    difficulty: QuestionDifficulty
    answer: int
    en: Version
    fr: Version

    @model_validator(mode="after")
    def _rules(self) -> Self:
        problems = content_problems(self.en, self.fr, self.answer)
        texts = [t for v in (self.en, self.fr) for t in (v.prompt, v.explanation, *v.options)]
        if any(LINK.search(t) for t in texts):
            problems.append("a link or web address; questions never contain one")
        if problems:
            raise ValueError("; ".join(problems))
        return self


class AssessmentAnswer(BaseModel):
    questions: list[DraftQuestion] = Field(min_length=1, max_length=MAX_DRAFTS)


ASSESSMENT_AGENT = AgentDefinition(
    name="assessment",
    instructions=ASSESSMENT_PROMPT,
    answer_model=AssessmentAnswer,
    max_steps=2,
)


class Correction(BaseModel):
    why: Why
    prompt: str
    """The dropped draft's English prompt, so a reviewer can see what was left out."""


def assessment_context(
    *,
    skill_id: str,
    name_en: str,
    name_fr: str,
    difficulty: QuestionDifficulty,
    count: int,
    existing: Sequence[str],
) -> dict[str, JsonValue]:
    """`existing`: the skill's current prompts (any status), most recent last."""
    return {
        "skill": {"id": skill_id, "name_en": name_en, "name_fr": name_fr},
        "difficulty": difficulty,
        "count": max(1, min(count, MAX_DRAFTS)),
        "existing_questions": [str(p) for p in list(existing)[-MAX_EXISTING:]],
    }


def assessment_runner(llm: LLMClient, existing_fr: Sequence[str] = ()) -> Runner:
    """Runs the agent and returns the checked drafts. `existing_fr`: the French prompts
    too, for the duplicate check (the agent only sees the English ones)."""

    def run(message: AgentMessage) -> dict[str, JsonValue]:
        result = run_agent(
            ASSESSMENT_AGENT,
            task=message.task,
            context=message.context,
            language=message.language,
            llm=llm,
        )
        context = message.context
        existing = [str(p) for p in context["existing_questions"]]  # type: ignore[union-attr]
        drafts, corrections = check_drafts(
            result.answer,
            difficulty=str(context["difficulty"]),
            count=int(context["count"]),  # type: ignore[arg-type]
            existing=[*existing, *existing_fr],
        )
        return {
            "drafts": [d.model_dump(mode="json") for d in drafts],
            "corrections": [c.model_dump(mode="json") for c in corrections],
        }

    return run


def check_drafts(
    answer: AssessmentAnswer, *, difficulty: str, count: int, existing: Sequence[str]
) -> tuple[list[DraftQuestion], list[Correction]]:
    kept: list[DraftQuestion] = []
    corrections: list[Correction] = []
    seen = [_normalized(p) for p in existing]
    for draft in answer.questions:
        if draft.difficulty != difficulty:
            corrections.append(Correction(why="wrong_difficulty", prompt=draft.en.prompt))
            continue
        prompts = [_normalized(draft.en.prompt), _normalized(draft.fr.prompt)]
        if any(similar(p, s) for p in prompts for s in seen):
            corrections.append(Correction(why="near_duplicate", prompt=draft.en.prompt))
            continue
        kept.append(draft)
        seen += prompts
    return kept[:count], corrections


def similar(a: str, b: str) -> bool:
    return SequenceMatcher(None, a, b).ratio() >= DUPLICATE_SIMILARITY


def _normalized(text: str) -> str:
    return " ".join(text.lower().split())
