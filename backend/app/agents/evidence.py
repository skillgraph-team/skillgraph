"""The Evidence Evaluation Agent (M6.3): for a batch of skills in one LLM call, judges each
piece of each skill's evidence (`supports` / `weak`, a reason code, one sentence in the
user's language). SkillGraph's rules then compute each skill's status and confidence from
those judgements (T-211).

    context = evidence_context({"react": [EvidenceItem(...), ...], ...})  # task "judge_skills"
    evidence_runner(llm)(message)
    # {"skills": {"react": {"judgements": [...], "status", "confidence", "reason",
    #                       "corrections": [...]}, ...}}

Several skills go in one call because the instructions are far longer than one skill's
evidence, and the free model limits how many calls a day we can make (T-447). A skill the
model leaves out of its answer is left out of the result: the caller decides (the "build
profile" workflow gives it the rules' judgement).

The workflow sends only what has to be read: sentences, and code whose use is doubtful
(M18.8, app/skills/who_decides.py). The checks below still cover every type.

How it works, step by step:
1. The instructions are the approved prompt, `docs/design/prompts/evidence_agent.prompt.txt`,
   loaded as is. The context is each skill's id and its evidence (id, source, type, quote,
   language, location). Assessment evidence is refused (D-014: nothing is assessed in the
   MVP), so `assessed` can never come out.
2. The agent loop (M5.1) runs it; the batch's skill and evidence ids are the only ids it
   may cite, so an answer citing any other is sent back (M5.2).
3. `check_judgements` makes the judgements safe before anything is computed. It never
   raises a judgement, only lowers or fills in (the agent must never overstate):
   - a piece it didn't judge counts as `weak` / `not_judged`; a piece judged twice keeps
     the first judgement;
   - `supports` on a context type (cv_education, repo_dependency, repo_readme) becomes
     `weak` with that type's reason;
   - `supports` on a repo_language that fails share >= 10 / owned / not a fork becomes
     `weak` with the failing condition as reason;
   - `supports` on a repo_code that fails section 3.2b (a fork, a file the person didn't
     write in, someone else's repo) becomes `weak` with the failing condition as reason; so does one
     on a project tool's starter file that nobody changed (`own_lines` is 0);
   - a reason code that doesn't fit the type and judgement is replaced by the one that
     does (e.g. `named_in_summary` on a skills-list entry → `named_in_list`).
   Each change is listed in `corrections`, for the run log and the evaluation.
4. `status_rules.compute` turns the judgements into status, confidence and the deciding
   reason; `status_rules.validate` double-checks the guardrails (evidence model §7).

No tools and no database: the evidence comes in the context, and a service saves the
result (M6.4).
"""

from collections.abc import Mapping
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
from app.skills.status_rules import (
    Link,
    SkillResult,
    code_link_problem,
    compute,
    language_link_ok,
    trivial_code,
    untouched_template,
    validate,
)
from app.skills.who_decides import CHECKED_LINK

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
        "weak": ("language_share_low", "not_owned_repo", "forked_repo", "not_author"),
    },
    "repo_code": {
        "supports": ("code_uses_skill",),
        "weak": ("template_or_trivial_code", "forked_repo", "not_author", "not_owned_repo"),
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
    "code_conditions_fail",
    "untouched_template",
    "trivial_code",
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


def rules_only(item: EvidenceItem) -> bool:
    """Evidence no agent may ever judge: self-tests and confirmations (D-040), and a
    certificate whose credential link was checked or didn't match (D-043): a fact from the
    check. Matching leaves it out (app/services/matches.py), so don't widen this to save the
    Evidence Agent work: that is `rules_decide` (app/skills/who_decides.py)."""
    if item.type in RULES_ONLY_TYPES:
        return True
    return item.type == "certificate" and item.location.get("link_status") in CHECKED_LINK


class LinkJudgement(BaseModel):
    evidence_id: EvidenceRef
    judgement: Judgement
    reason_code: str = Field(max_length=64)
    explanation: str | None = Field(default=None, max_length=600)


class SkillJudgements(BaseModel):
    skill_id: SkillRef
    judgements: list[LinkJudgement]


class EvidenceAnswer(BaseModel):
    skills: list[SkillJudgements] = Field(min_length=1)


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


def evidence_context(batch: Mapping[str, list[EvidenceItem]]) -> dict[str, JsonValue]:
    """`batch`: skill id -> its evidence. Evidence ids are unique over the whole batch,
    except that one piece may be evidence for several skills."""
    skills: list[JsonValue] = []
    for skill_id, evidence in batch.items():
        if any(e.type == "assessment" for e in evidence):
            raise AssessmentNotAllowedError(f"assessment evidence for {skill_id} (D-014)")
        items: list[JsonValue] = [_shown(e) for e in evidence]
        skills.append({"skill_id": skill_id, "evidence": items})
    return {"skills": skills}


def _shown(item: EvidenceItem) -> JsonValue:
    """The piece without what only the screen needs: a link says nothing about the code."""
    if item.type != "repo_code":
        return item.model_dump(mode="json")
    location = {k: v for k, v in item.location.items() if k not in ("url", "weight")}
    return item.model_copy(update={"location": location}).model_dump(mode="json")


class _SkillContext(BaseModel):
    skill_id: str
    evidence: list[EvidenceItem]


class _BatchContext(BaseModel):
    skills: list[_SkillContext]


def evidence_runner(llm: LLMClient) -> Runner:
    """Runs the agent once on the message's batch; returns each skill's checked judgements
    and what the rules compute from them."""

    def run(message: AgentMessage) -> dict[str, JsonValue]:
        batch = _BatchContext.model_validate(message.context).skills
        result = run_agent(
            EVIDENCE_AGENT,
            task=message.task,
            context=message.context,
            language=message.language,
            llm=llm,
            known_refs={
                "skill": [s.skill_id for s in batch],
                "evidence": [e.evidence_id for s in batch for e in s.evidence],
            },
        )
        given: dict[str, list[LinkJudgement]] = {}
        for answer in result.answer.skills:
            given.setdefault(answer.skill_id, []).extend(answer.judgements)
        skills: dict[str, JsonValue] = {
            s.skill_id: _checked(given[s.skill_id], s.evidence)
            for s in batch
            if s.skill_id in given
        }
        return {"skills": skills}

    return run


def _checked(given: list[LinkJudgement], evidence: list[EvidenceItem]) -> dict[str, JsonValue]:
    judgements, corrections, computed = judge_skill(given, evidence)
    return {
        "judgements": [j.model_dump(mode="json") for j in judgements],
        "status": computed.status,
        "confidence": computed.confidence,
        "reason": computed.reason.model_dump(mode="json"),
        "corrections": [c.model_dump(mode="json") for c in corrections],
    }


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
        first.setdefault(j.evidence_id, j)  # one cited for another skill is never looked up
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
    if j.judgement == "supports" and item.type == "repo_code":
        problem = code_link_problem(item.location)
        if problem is not None:
            return _as(j, "weak", problem), "code_conditions_fail"
        if untouched_template(item.location):
            return _as(j, "weak", "template_or_trivial_code"), "untouched_template"
        if trivial_code(item.location):
            return _as(j, "weak", "template_or_trivial_code"), "trivial_code"
    fitting = allowed.get(j.judgement, ())
    if j.reason_code in fitting or (j.judgement == "weak" and j.reason_code == INFERRED):
        return j, None
    return _as(j, j.judgement, fitting[0]), "reason_doesnt_fit_type"


def _failing_condition(location: dict[str, Any]) -> str:
    if location.get("is_fork") is not False:
        return "forked_repo"
    if location.get("owned") is not True:
        return "not_owned_repo"
    if location.get("authored") is False:
        return "not_author"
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
