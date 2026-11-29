"""The Opportunity Agent (M7.2, System C): turns one posting's text into structured
requirements (`PostingRequirements`: skills required or nice to have, experience,
qualifications), with skills mapped to the skill list.

    runner = opportunity_runner(llm, catalogue)   # catalogue: app/agents/profile.py
    # task "extract_requirements", context = opportunity_context(text, catalogue)
    runner(message)   # {"requirements": {...}, "rejected": [{"item": ..., "reason": ...}]}

How it works, step by step:
1. The instructions are `docs/design/prompts/opportunity_agent.prompt.txt`, loaded as
   is. The context is the posting (`text`) and the skill list, one `"<id>: <English
   name>"` line per skill (the same list the Profile Agent gets).
2. The agent loop (M5.1) runs it with every skill id as a known id, so an answer citing
   an id off the list is sent back to the model with the unknown ids (M5.2).
3. `check_requirements` then checks the answer against the posting, as the Profile
   Agent does for CVs (T-215), because the prompt alone can't guarantee it:
   - every `raw_text` is in the posting, word for word (a trailing "…" is allowed), else
     `quote_not_in_source`;
   - a broad area (category `area`) is kept only if its `raw_text` names it, else
     `area_not_named`;
   - a `raw_text` over 300 characters is cut at a word and marked "…";
   - a skill listed twice is kept once, with the higher importance.
   Experience and qualification items get the same quote check.

The agent only reads what it's given: no tools, no database, and it never sees a
profile. `app/services/opportunity_requirements.py` saves the result.
"""

from collections.abc import Iterable
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, JsonValue

from app.agents.profile import SkillCatalogue, cut_long_quote, quote_names
from app.agents.runtime.definition import AgentDefinition
from app.agents.runtime.loop import run_agent
from app.agents.runtime.messages import AgentMessage
from app.agents.runtime.orchestrator import Runner
from app.llm.client import LLMClient
from app.opportunities.requirements import (
    ExperienceRequirement,
    PostingRequirements,
    QualificationRequirement,
    Requirement,
    SkillRequirement,
)

PROMPT_FILE = (
    Path(__file__).resolve().parents[3]
    / "docs"
    / "design"
    / "prompts"
    / "opportunity_agent.prompt.txt"
)
OPPORTUNITY_PROMPT = PROMPT_FILE.read_text(encoding="utf-8")
"""The prompt, as is. Change it there, not here."""

ELLIPSIS = "…"
Item = SkillRequirement | ExperienceRequirement | QualificationRequirement
Reason = Literal["unknown_skill", "quote_not_in_source", "area_not_named"]


class RejectedItem(BaseModel):
    item: Item
    reason: Reason


OPPORTUNITY_AGENT = AgentDefinition(
    name="opportunity",
    instructions=OPPORTUNITY_PROMPT,
    answer_model=PostingRequirements,
    max_steps=3,  # an answer, and up to two corrections of unknown ids
)


def opportunity_context(text: str, catalogue: SkillCatalogue) -> dict[str, JsonValue]:
    skill_list: list[JsonValue] = [f"{s.id}: {s.name_en}" for s in catalogue.skills.values()]
    return {"posting": {"text": text}, "skill_list": skill_list}


def opportunity_runner(llm: LLMClient, catalogue: SkillCatalogue) -> Runner:
    """Runs the agent on the message's posting and returns the checked requirements."""
    known = {"skill": list(catalogue.skills)}

    def run(message: AgentMessage) -> dict[str, JsonValue]:
        posting = message.context["posting"]
        assert isinstance(posting, dict) and isinstance(posting["text"], str)
        result = run_agent(
            OPPORTUNITY_AGENT,
            task=message.task,
            context=message.context,
            language=message.language,
            llm=llm,
            known_refs=known,
        )
        kept, rejected = check_requirements(
            result.answer, text=posting["text"], catalogue=catalogue
        )
        return {
            "requirements": kept.model_dump(mode="json"),
            "rejected": [r.model_dump(mode="json") for r in rejected],
        }

    return run


def check_requirements(
    answer: PostingRequirements, *, text: str, catalogue: SkillCatalogue
) -> tuple[PostingRequirements, list[RejectedItem]]:
    rejected: list[RejectedItem] = []

    def keep(item: Item) -> bool:
        reason = _problem(item, text, catalogue)
        if reason is not None:
            rejected.append(RejectedItem(item=item, reason=reason))
        return reason is None

    skills: dict[str, SkillRequirement] = {}
    for item in answer.skills:
        if not keep(item):
            continue
        fixed = _fixed(item)
        old = skills.get(fixed.skill_id)
        if old is None or (old.importance == "nice_to_have" and fixed.importance == "required"):
            skills[fixed.skill_id] = fixed
    return (
        PostingRequirements(
            skills=list(skills.values()),
            experience=_unique(_fixed(e) for e in answer.experience if keep(e)),
            qualifications=_unique(_fixed(q) for q in answer.qualifications if keep(q)),
        ),
        rejected,
    )


def _problem(item: Item, text: str, catalogue: SkillCatalogue) -> Reason | None:
    skill = catalogue.skills.get(item.skill_id) if isinstance(item, SkillRequirement) else None
    if isinstance(item, SkillRequirement) and skill is None:
        return "unknown_skill"  # the loop already refuses these; checked again to be safe
    quote = item.raw_text.strip().removesuffix(ELLIPSIS).rstrip()
    if not quote or quote not in text:
        return "quote_not_in_source"
    if skill is not None and skill.category == "area" and not quote_names(skill, item.raw_text):
        return "area_not_named"
    return None


def _fixed[I: Requirement](item: I) -> I:
    return item.model_copy(update={"raw_text": cut_long_quote(item.raw_text.strip())})


def _unique[I: Requirement](items: Iterable[I]) -> list[I]:
    out: list[I] = []
    for item in items:
        if item not in out:
            out.append(item)
    return out
