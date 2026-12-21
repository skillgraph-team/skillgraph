"""The Evidence Evaluation Agent (M6.3): for one skill, judges each piece of its evidence
(`supports` / `weak`, a reason code, one sentence in the user's language). SkillGraph's
rules then compute the status and confidence from those judgements (T-211).

    context = evidence_context("react", [EvidenceItem(...), ...])   # task "judge_skill"
    evidence_runner(llm)(message)
    # {"skill_id", "judgements": [...], "status", "confidence", "reason", "corrections": [...]}

How it works, step by step:
1. The instructions are the approved prompt, `docs/design/prompts/evidence_agent.prompt.txt`,
   loaded as is. The context is the skill id and its evidence (id, source, type, quote,
   language, location). Assessment evidence is refused (D-014: nothing is assessed in the
   MVP), so `assessed` can never come out.
2. The agent loop (M5.1) runs it; the skill id and the evidence ids are the only ids it
   may cite, so an answer citing any other is sent back (M5.2).
3. `check_judgements` makes the judgements safe before anything is computed. It never
   raises a judgement, only lowers or fills in (the agent must never overstate):
   - a piece it didn't judge counts as `weak` / `not_judged`; a piece judged twice keeps
     the first judgement;
   - `supports` on a context type (cv_education, repo_dependency, repo_readme) becomes
     `weak` with that type's reason;
   - `supports` on a repo_language that fails share >= 10 / owned / not a fork becomes
     `weak` with the failing condition as reason;
   - a reason code that doesn't fit the type and judgement is replaced by the one that
     does (e.g. `named_in_summary` on a skills-list entry → `named_in_list`).
   Each change is listed in `corrections`, for the run log and the evaluation.
4. `status_rules.compute` turns the judgements into status, confidence and the deciding
   reason; `status_rules.validate` double-checks the guardrails (evidence model §7).

No tools and no database: the evidence comes in the context, and a service saves the
result (M6.4).
"""

from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field, JsonValue

from app.agents.runtime.definition import AgentDefinition
from app.agents.runtime.loop import run_agent
from app.agents.runtime.messages import AgentMessage
from app.agents.runtime.orchestrator import Runner
from app.agents.runtime.refs import EvidenceRef, SkillRef
from app.db.values import EvidenceType, Judgement, SourceLanguage
from app.llm.client import LLMClient
from app.skills.status_rules import Link, SkillResult, compute, language_link_ok, validate

PROMPT_FILE = (
    Path(__file__).resolve().parents[3]
    / "docs"
    / "design"
    / "prompts"
    / "evidence_agent.prompt.txt"
)
EVIDENCE_PROMPT = PROMPT_FILE.read_text(encoding="utf-8")
"""The approved prompt (M6.1), as is. Change it there, not here."""

NOT_JUDGED = "not_judged"
"""Reason code for a piece the agent skipped (new in M6.3; the evidence model allows new
codes, §3.4)."""

# Evidence model §3.2: the reason codes each (type, judgement) can have. The first one is
# used when the agent's code doesn't fit.
ALLOWED_REASONS: dict[str, dict[str, tuple[str, ...]]] = {
    "cv_skills_list": {"supports": ("named_in_list",), "weak": ("wants_to_learn",)},
    "cv_summary": {"supports": ("named_in_summary",), "weak": ("wants_to_learn",)},
    "cv_experience": {"supports": ("concrete_work",), "weak": ("vague_mention",)},
    "cv_project": {"supports": ("concrete_work",), "weak": ("vague_mention",)},
    "manual_project": {"supports": ("concrete_work",), "weak": ("vague_mention",)},
    "portfolio_project": {"supports": ("concrete_work",), "weak": ("vague_mention",)},
    "certificate": {"supports": ("certificate_match",), "weak": ("certificate_loose",)},
    "repo_language": {
        "supports": ("language_share_ok",),
        "weak": ("language_share_low", "not_owned_repo", "forked_repo"),
    },
    "repo_code": {
        "supports": ("code_uses_skill",),
        "weak": ("template_or_trivial_code", "forked_repo", "not_owned_repo"),
    },
    "cv_education": {"weak": ("education_only",)},
    "repo_dependency": {"weak": ("dependency_only",)},
    "repo_readme": {"weak": ("readme_only",)},
    "user_added": {"supports": ("added_by_user",)},
}
INFERRED = "inferred_from_related"  # weak on any type (evidence model §3.3)

Why = Literal[
    "not_judged",
    "context_type_never_supports",
    "language_conditions_fail",
    "reason_doesnt_fit_type",
]


class AssessmentNotAllowedError(ValueError):
    """Assessment evidence was passed in; nothing is assessed in the MVP (D-014)."""


class EvidenceItem(BaseModel):
    """One piece of evidence for the skill, as the agent sees it."""

    evidence_id: str
    source_id: str | None
    type: EvidenceType
    quote: str
    language: SourceLanguage
    location: dict[str, JsonValue] = {}


RULES_ONLY_TYPES = frozenset({"self_test", "assessment"})
"""Evidence types no agent ever judges (D-040): the result alone decides."""
CHECKED_LINK = frozenset({"checked", "mismatch"})


def rules_only(item: EvidenceItem) -> bool:
    """Evidence no agent judges: self-tests and confirmations (D-040), and a certificate
    whose credential link was checked or didn't match (D-043): a fact from the check."""
    if item.type in RULES_ONLY_TYPES:
        return True
    return item.type == "certificate" and item.location.get("link_status") in CHECKED_LINK


class LinkJudgement(BaseModel):
    evidence_id: EvidenceRef
    judgement: Judgement
    reason_code: str = Field(max_length=64)
    explanation: str | None = Field(default=None, max_length=600)


class EvidenceAnswer(BaseModel):
    skill_id: SkillRef
    judgements: list[LinkJudgement]


class Correction(BaseModel):
    evidence_id: str
    why: Why
    from_judgement: Judgement | None
    from_reason: str | None


EVIDENCE_AGENT = AgentDefinition(
    name="evidence",
    instructions=EVIDENCE_PROMPT,
    answer_model=EvidenceAnswer,
    max_steps=3,  # an answer, and up to two corrections of unknown ids
)


def evidence_context(skill_id: str, evidence: list[EvidenceItem]) -> dict[str, JsonValue]:
    if any(e.type == "assessment" for e in evidence):
        raise AssessmentNotAllowedError(f"assessment evidence for {skill_id} (D-014)")
    items: list[JsonValue] = [e.model_dump(mode="json") for e in evidence]
    return {"skill_id": skill_id, "evidence": items}


def evidence_runner(llm: LLMClient) -> Runner:
    """Runs the agent on the message's skill and evidence; returns the checked judgements
    and what the rules compute from them."""

    def run(message: AgentMessage) -> dict[str, JsonValue]:
        skill_id = str(message.context["skill_id"])
        raw = message.context["evidence"]
        assert isinstance(raw, list), "context must come from evidence_context()"
        evidence = [EvidenceItem.model_validate(e) for e in raw]
        result = run_agent(
            EVIDENCE_AGENT,
            task=message.task,
            context=message.context,
            language=message.language,
            llm=llm,
            known_refs={"skill": [skill_id], "evidence": [e.evidence_id for e in evidence]},
        )
        judgements, corrections, computed = judge_skill(result.answer.judgements, evidence)
        return {
            "skill_id": skill_id,
            "judgements": [j.model_dump(mode="json") for j in judgements],
            "status": computed.status,
            "confidence": computed.confidence,
            "reason": computed.reason.model_dump(mode="json"),
            "corrections": [c.model_dump(mode="json") for c in corrections],
        }

    return run


def judge_skill(
    judgements: list[LinkJudgement], evidence: list[EvidenceItem]
) -> tuple[list[LinkJudgement], list[Correction], SkillResult]:
    """Steps 3-4 for one skill: the safe judgements, their corrections, and the status,
    confidence and reason the rules compute from them."""
    judgements, corrections = check_judgements(judgements, evidence)
    links = [_link(j, e) for j, e in zip(judgements, evidence, strict=True)]
    computed = compute(links)
    validate(links, computed.status, computed.confidence)  # evidence model §7
    return judgements, corrections, computed


def check_judgements(
    judgements: list[LinkJudgement], evidence: list[EvidenceItem]
) -> tuple[list[LinkJudgement], list[Correction]]:
    """One safe judgement per piece, in the evidence's order (see step 3 above)."""
    first: dict[str, LinkJudgement] = {}
    for j in judgements:
        first.setdefault(j.evidence_id, j)  # extras for unknown ids can't be here (refs)
    out: list[LinkJudgement] = []
    corrections: list[Correction] = []
    for item in evidence:
        given = first.get(item.evidence_id)
        if given is None:
            out.append(
                LinkJudgement(
                    evidence_id=item.evidence_id, judgement="weak", reason_code=NOT_JUDGED
                )
            )
            corrections.append(
                Correction(
                    evidence_id=item.evidence_id,
                    why="not_judged",
                    from_judgement=None,
                    from_reason=None,
                )
            )
            continue
        fixed, why = _fix(given, item)
        out.append(fixed)
        if why is not None:
            corrections.append(
                Correction(
                    evidence_id=item.evidence_id,
                    why=why,
                    from_judgement=given.judgement,
                    from_reason=given.reason_code,
                )
            )
    return out, corrections


def _fix(j: LinkJudgement, item: EvidenceItem) -> tuple[LinkJudgement, Why | None]:
    allowed = ALLOWED_REASONS.get(item.type, {})
    if j.judgement == "supports" and "supports" not in allowed:
        return _as(j, "weak", allowed["weak"][0]), "context_type_never_supports"
    if (
        j.judgement == "supports"
        and item.type == "repo_language"
        and not language_link_ok(item.location)
    ):
        return _as(j, "weak", _failing_condition(item.location)), "language_conditions_fail"
    fitting = allowed.get(j.judgement, ())
    if j.reason_code in fitting or (j.judgement == "weak" and j.reason_code == INFERRED):
        return j, None
    return _as(j, j.judgement, fitting[0]), "reason_doesnt_fit_type"


def _failing_condition(location: dict[str, Any]) -> str:
    if location.get("is_fork") is not False:
        return "forked_repo"
    if location.get("owned") is not True:
        return "not_owned_repo"
    return "language_share_low"


def _as(j: LinkJudgement, judgement: Judgement, reason: str) -> LinkJudgement:
    return j.model_copy(update={"judgement": judgement, "reason_code": reason})


def _link(j: LinkJudgement, item: EvidenceItem) -> Link:
    return Link(
        evidence_id=item.evidence_id,
        source_id=item.source_id,
        type=item.type,
        judgement=j.judgement,
        reason_code=j.reason_code,
        location=item.location,
    )
