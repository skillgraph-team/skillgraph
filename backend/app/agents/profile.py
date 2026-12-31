"""The Profile Agent (M6.2): finds the skills one source (a CV, a project the person
typed, or their portfolio website's text, M12.9) names or describes, maps each to the
skill list, and quotes the text it came from.

    catalogue = load_catalogue(session)              # or catalogue_from_taxonomy(...)
    runner = profile_runner(llm, catalogue)          # a Runner for the orchestrator (M5.3)
    # task "find_skills", context = profile_context("cv", cv_text, catalogue)
    runner(message)  # {"findings": [...], "rejected": [{"finding": ..., "reason": ...}]}

How it works, step by step:
1. The instructions are the approved prompt, `docs/design/prompts/profile_agent.prompt.txt`,
   loaded as is. The context is the source (`kind`, `text`) and the skill list, one
   `"<id>: <English name>"` line per skill (`profile_context`).
2. The agent loop (M5.1) runs it with every skill id as a known id, so an answer citing
   an id off the list is sent back to the model with the unknown ids (M5.2).
3. `check_findings` then checks each finding against the source (T-215), because the
   prompt alone can't guarantee these:
   - the quote is in the source text, word for word (a trailing "…" is allowed: the
     prompt asks the model to cut long sentences that way), else `quote_not_in_source`;
   - a typed project's findings are all `manual_project` and a portfolio's all
     `portfolio_project` (fixed, D-043), and a CV finding can't be either
     (`wrong_evidence_type`);
   - a broad area (skill list category `area`) is kept only if the quote names it, by its
     name or an alias (the same names System A matches), else `area_not_named`;
   - a quote over 300 characters is cut at a word and marked "…" (evidence model §6);
   - the same (skill, type, quote) twice is kept once.
   Rejected findings are returned with their reason, for the run log and the evaluation.

The agent only reads what it's given: no tools, no database. A service saves the
findings as evidence (M6.4).
"""

from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, JsonValue
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.runtime.definition import AgentDefinition
from app.agents.runtime.loop import run_agent
from app.agents.runtime.messages import AgentMessage
from app.agents.runtime.orchestrator import Runner
from app.agents.runtime.refs import SkillRef
from app.db.models import Skill, SkillAlias
from app.llm.client import LLMClient
from app.skills.normalize import normalize
from app.skills.taxonomy import Taxonomy, retired_ids

PROMPT_FILE = (
    Path(__file__).resolve().parents[3] / "docs" / "design" / "prompts" / "profile_agent.prompt.txt"
)
PROFILE_PROMPT = PROMPT_FILE.read_text(encoding="utf-8")
"""The approved prompt (M6.1), as is. Change it there, not here."""

QUOTE_MAX = 300
ELLIPSIS = "…"
SourceKind = Literal["cv", "manual_project", "portfolio"]
ProfileEvidenceType = Literal[
    "cv_skills_list",
    "cv_summary",
    "cv_experience",
    "cv_project",
    "cv_education",
    "manual_project",
    "portfolio_project",
]


class ProfileSource(BaseModel):
    """The one source the agent reads (`profile_context`)."""

    kind: SourceKind
    text: str


class ProfileFinding(BaseModel):
    skill_id: SkillRef
    evidence_type: ProfileEvidenceType
    quote: str
    section: str | None = None


class ProfileAnswer(BaseModel):
    findings: list[ProfileFinding]


class Rejected(BaseModel):
    finding: ProfileFinding
    reason: Literal["unknown_skill", "quote_not_in_source", "wrong_evidence_type", "area_not_named"]


@dataclass(frozen=True)
class CatalogueSkill:
    id: str
    name_en: str
    category: str | None
    keys: frozenset[str]
    """Normalized names and aliases (app/skills/normalize.py), to check area names."""


@dataclass(frozen=True)
class SkillCatalogue:
    skills: dict[str, CatalogueSkill]


PROFILE_AGENT = AgentDefinition(
    name="profile",
    instructions=PROFILE_PROMPT,
    answer_model=ProfileAnswer,
    max_steps=3,  # an answer, and up to two corrections of unknown ids
)


def catalogue_from_taxonomy(taxonomy: Taxonomy) -> SkillCatalogue:
    """From the skill list files (app/skills/data/), e.g. in tests or the evaluation."""
    aliases: dict[str, list[str]] = {}
    for alias in taxonomy.aliases:
        aliases.setdefault(alias.skill_id, []).append(alias.alias)
    return _catalogue(
        (s.id, s.name_en, s.name_fr, s.category or None, aliases.get(s.id, []))
        for s in taxonomy.skills
    )


def load_catalogue(session: Session) -> SkillCatalogue:
    """From the database (the skill list loaded with `python -m app.skills.taxonomy`)."""
    retired = retired_ids()
    aliases: dict[str, list[str]] = {}
    for alias in session.scalars(select(SkillAlias)):
        aliases.setdefault(alias.skill_id, []).append(alias.alias)
    return _catalogue(
        (s.id, s.name_en, s.name_fr, s.category, aliases.get(s.id, []))
        for s in session.scalars(select(Skill).order_by(Skill.id))
        if s.id not in retired
    )


def profile_context(kind: SourceKind, text: str, catalogue: SkillCatalogue) -> dict[str, JsonValue]:
    skill_list: list[JsonValue] = [f"{s.id}: {s.name_en}" for s in catalogue.skills.values()]
    return {"source": {"kind": kind, "text": text}, "skill_list": skill_list}


def profile_runner(llm: LLMClient, catalogue: SkillCatalogue) -> Runner:
    """Runs the agent on the message's source and returns the checked findings."""
    known = {"skill": list(catalogue.skills)}

    def run(message: AgentMessage) -> dict[str, JsonValue]:
        source = ProfileSource.model_validate(message.context["source"])
        result = run_agent(
            PROFILE_AGENT,
            task=message.task,
            context=message.context,
            language=message.language,
            llm=llm,
            known_refs=known,
        )
        kept, rejected = check_findings(
            result.answer.findings, kind=source.kind, text=source.text, catalogue=catalogue
        )
        return {
            "findings": [f.model_dump(mode="json") for f in kept],
            "rejected": [r.model_dump(mode="json") for r in rejected],
        }

    return run


FIXED_TYPES: dict[str, ProfileEvidenceType] = {
    "manual_project": "manual_project",
    "portfolio": "portfolio_project",
}
"""Sources whose every finding has one type, whatever the model says."""


def check_findings(
    findings: Iterable[ProfileFinding], *, kind: SourceKind, text: str, catalogue: SkillCatalogue
) -> tuple[list[ProfileFinding], list[Rejected]]:
    kept: list[ProfileFinding] = []
    rejected: list[Rejected] = []
    seen: set[tuple[str, str, str]] = set()
    for finding in findings:
        skill = catalogue.skills.get(finding.skill_id)
        reason = _problem(finding, skill, kind, text)
        if reason is not None:
            rejected.append(Rejected(finding=finding, reason=reason))
            continue
        fixed = finding.model_copy(
            update={
                "evidence_type": FIXED_TYPES.get(kind, finding.evidence_type),
                "quote": cut_long_quote(finding.quote.strip()),
            }
        )
        key = (fixed.skill_id, fixed.evidence_type, fixed.quote)
        if key not in seen:
            seen.add(key)
            kept.append(fixed)
    return kept, rejected


def _problem(
    finding: ProfileFinding, skill: CatalogueSkill | None, kind: SourceKind, text: str
) -> (
    Literal["unknown_skill", "quote_not_in_source", "wrong_evidence_type", "area_not_named"] | None
):
    if skill is None:
        return "unknown_skill"  # the loop already refuses these; checked again to be safe
    if kind == "cv" and finding.evidence_type in FIXED_TYPES.values():
        return "wrong_evidence_type"
    quote = finding.quote.strip().removesuffix(ELLIPSIS).rstrip()
    if not quote or quote not in text:
        return "quote_not_in_source"
    if skill.category == "area" and not quote_names(skill, finding.quote):
        return "area_not_named"
    return None


def quote_names(skill: CatalogueSkill, quote: str) -> bool:
    """Whether `quote` names `skill` by its name or an alias (also used by the Opportunity
    Agent)."""
    words = f" {normalize(quote)} "
    return any(f" {key} " in words for key in skill.keys)


def cut_long_quote(quote: str) -> str:
    if len(quote) <= QUOTE_MAX:
        return quote
    head = quote[: QUOTE_MAX - 1]
    if " " in head:
        head = head[: head.rindex(" ")]
    return head.rstrip(" ,;:") + ELLIPSIS


def _catalogue(
    rows: Iterable[tuple[str, str, str | None, str | None, list[str]]],
) -> SkillCatalogue:
    skills = {
        skill_id: CatalogueSkill(
            id=skill_id,
            name_en=name_en,
            category=category,
            keys=frozenset(
                key for key in (normalize(n) for n in (name_en, name_fr or "", *aliases)) if key
            ),
        )
        for skill_id, name_en, name_fr, category, aliases in rows
    }
    return SkillCatalogue(skills=skills)
