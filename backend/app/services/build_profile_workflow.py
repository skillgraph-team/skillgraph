"""The "Build profile" workflow (M6.4), System C: the orchestrator runs the Profile Agent,
then the Evidence Evaluation Agent, and the result is saved as the user's profile.
Started in the background with `POST /runs {"workflow": "build_profile"}` (M5.7).

How it works, step by step:
1. Read (no writes yet): the user's sources, the skill list, and what the rules find in
   each source (the same finders as System A, D-006 choice 4: the systems differ in how
   they judge evidence).
2. Plan 1, one optional step per CV (or LinkedIn export), typed project or portfolio
   website (M12.9): the Profile Agent (M6.2) finds the skills it names or describes.
   A step that fails only loses the agent's extras: that source still has what the
   rules found.
3. Merge per source: the rules' findings, plus the agent's findings for (skill, type)
   pairs the rules missed (a finding with the same quote and type gets the skill added).
   Repos come from the rules only (the Profile Agent reads text). Every piece gets a
   short draft id ("e1", "e2", ...) for the agents to cite.
4. The rules judge the evidence that is a fact, not a reading (`rules_decide`, M18.8,
   D-049): language shares, packages, clear or failed code, self-tests... It never goes to
   an agent, and has no explanation. A skill can have both kinds: all its links count.
   Plan 2, one optional step per batch of skills (`batches_of`): the Evidence Agent (M6.3)
   judges the rest, a whole batch in one call. With nothing left to judge there is no
   Plan 2, and the run succeeds. A skill it didn't judge falls back to the rules'
   judgement (`judge`, as System A): its batch still failed after its retries (issue
   #138), the agent left it out of its answer, or there were too many batches for one
   plan. Those skills are listed in the run's result as `judged_by_rules`. If every batch
   fails, the agent judged nothing, and the run fails: the previous profile stays, which
   may be a better one the agents built.
5. Only if both plans ended well (succeeded or partial): save everything in one go
   (app/services/profile_save.py) and keep the changes since the last build as the
   run's result (`GET /runs/{id}` → `result`). A failed or stopped run saves nothing,
   so the previous profile stays as it was. If no agent answered because none was needed
   (repos only), the profile is saved as built by the rules, which is what happened.

Both plans share one run budget (`LIMITS`) and the run's id, and every step is saved to
the run log as it ends (M5.7).
"""

import uuid
from collections.abc import Callable, Mapping
from dataclasses import dataclass

from pydantic import BaseModel, JsonValue
from sqlalchemy.orm import Session

from app.agents.evidence import EvidenceItem, evidence_context, evidence_runner
from app.agents.profile import (
    ProfileFinding,
    SkillCatalogue,
    load_catalogue,
    profile_context,
    profile_runner,
)
from app.agents.runtime.limits import RunBudget, RunLimits
from app.agents.runtime.orchestrator import (
    MAX_PLAN_STEPS,
    Plan,
    PlanResult,
    PlanStep,
    RetryPolicy,
    RunStatus,
    StepCallback,
    combine_plans,
    run_plan,
)
from app.config import get_settings
from app.db.models import User
from app.db.values import CV_KINDS, Language
from app.llm.client import LLMClient
from app.llm.factory import build_provider
from app.llm.types import Provider
from app.services import run_log, usage
from app.services.background_runs import Workflow, WorkflowContext
from app.services.profile_save import (
    EvidenceDraft,
    JudgedLink,
    drafts_of,
    evidence_by_skill,
    rules_judgements,
    save_profile,
)
from app.services.source_findings import source_findings, sources_of
from app.services.source_fingerprint import sources_fingerprint
from app.skills.findings import Finding
from app.skills.matching import quote_language
from app.skills.who_decides import rules_decide

BATCH_SIZE = 8
"""Skills judged per Evidence Agent call (T-447): keeps the plan under its step limit (20)
for up to 160 skills."""
BATCH_PIECES = 24
"""Pieces of evidence per call, about: the answer has a sentence for each, and must fit in
`llm_max_output_tokens`. A skill with more pieces than this gets a call of its own."""
LIMITS = RunLimits(max_llm_calls=150, max_tokens=600_000, max_seconds=900)
"""One call per text source plus one per batch of skills, with room for repairs and
retries. A typical profile takes about 4 calls."""
TEXT_KINDS = (*CV_KINDS, "manual_project", "portfolio")
GOOD_ENDINGS: tuple[RunStatus, ...] = ("succeeded", "partial")


def _agent_kind(kind: str) -> str:
    """The Profile Agent reads a LinkedIn export as a CV (D-043): it knows `cv`,
    `manual_project` and `portfolio`."""
    return "cv" if kind in CV_KINDS else kind


def build_profile_workflow(
    provider_factory: Callable[[], Provider] | None = None,
) -> Workflow:
    """`provider_factory` gives the LLM provider for one run (default: the configured
    Gemini-then-Ollama list); tests pass a fake one."""
    make_provider = provider_factory or (lambda: build_provider(get_settings()))
    return Workflow(
        name="build_profile",
        system="multi_agent",
        run=lambda ctx: _run(ctx, make_provider()),
    )


def _run(ctx: WorkflowContext, provider: Provider) -> PlanResult:
    budget = RunBudget(LIMITS)
    llm = budget.client(provider)

    with ctx.session_factory() as session:
        inputs = _read_inputs(session, ctx.user_id)

    run = run_profile_agents(
        inputs.sources,
        inputs.rule_findings,
        inputs.catalogue,
        llm=llm,
        budget=budget,
        language=ctx.language,
        run_id=ctx.run_id,
        on_step=ctx.on_step,
    )
    if run.outcome.status in GOOD_ENDINGS:
        with ctx.session_factory() as session:
            user = session.get(User, ctx.user_id)
            if user is None:  # the account was deleted during the run: nothing to save
                return run.outcome
            changes = save_profile(
                session,
                user,
                source_ids=[s.id for s in inputs.sources],
                drafts=run.drafts,
                judged=run.links,
                run_id=ctx.run_id,
                agents_answered=bool(run.outcome.results),
                judged_by_rules=run.judged_by_rules,
                read_as=inputs.read_as,
            )
            # Last, so that rows are locked in the order a removal locks them (no deadlock).
            if run_log.content_removed(session, ctx.run_id):  # judged with repos now gone
                session.rollback()
                return run.outcome
            result = changes.model_dump(mode="json")
            result["sources_fingerprint"] = inputs.fingerprint  # for the weekly re-sync
            run_log.set_result(session, ctx.run_id, result)
            usage.count(session, "profile_built")  # M16.8: a day's count, no person
            session.commit()
    return run.outcome


@dataclass(frozen=True)
class AgentSource:
    """One source as the agents see it: plain values, no database objects."""

    id: uuid.UUID
    kind: str
    text: str
    language: str | None
    project_id: uuid.UUID | None = None


@dataclass(frozen=True)
class AgentProfileRun:
    """What `run_profile_agents` gives back: the run's outcome, every piece of evidence
    found (with its draft id), and the judgements per skill."""

    outcome: PlanResult
    drafts: list[EvidenceDraft]
    links: dict[str, list[JudgedLink]]
    judged_by_rules: tuple[str, ...] = ()
    """Skills the Evidence Agent was asked about and didn't judge (step 4): the rules did
    instead. Not those whose evidence is all facts."""


def run_profile_agents(
    sources: list[AgentSource],
    rule_findings: Mapping[uuid.UUID, list[Finding]],
    catalogue: SkillCatalogue,
    *,
    llm: LLMClient,
    budget: RunBudget,
    language: Language,
    run_id: uuid.UUID,
    on_step: StepCallback | None = None,
    retry: RetryPolicy | None = None,
) -> AgentProfileRun:
    """Steps 2-4 of the workflow, without a database: Plan 1, the merge, Plan 2. Also run
    by the evaluation on the test profiles (eval/agents.py, M6.6). `retry`: the steps'
    retry policy (default: 3 attempts); the evaluation's tests pass one without waits."""
    # Plan 1: the Profile Agent on every CV and typed project (at most MAX_PLAN_STEPS;
    # any more keep only the rules' findings, like a failed optional step).
    text_sources = [s for s in sources if s.kind in TEXT_KINDS and s.text][:MAX_PLAN_STEPS]
    found: PlanResult | None = None
    if text_sources:
        found = run_plan(
            Plan(
                steps=tuple(
                    PlanStep(
                        id=f"find_{i}",
                        agent="profile",
                        task="find_skills",
                        expected_schema="profile_findings_v1",
                        optional=True,
                        context=profile_context(_agent_kind(s.kind), s.text, catalogue),  # type: ignore[arg-type]
                    )
                    for i, s in enumerate(text_sources, start=1)
                )
            ),
            context={},
            language=language,
            runners={"profile": profile_runner(llm, catalogue)},
            budget=budget,
            run_id=run_id,
            on_step=on_step,
            retry=retry,
        )
        if found.status == "stopped":
            return AgentProfileRun(outcome=found, drafts=[], links={})

    agent_findings: dict[uuid.UUID, list[ProfileFinding]] = {}
    for i, source in enumerate(text_sources, start=1):
        step_result = found.results.get(f"find_{i}") if found else None
        if step_result is not None:
            agent_findings[source.id] = _FindResult.model_validate(step_result).findings

    drafts = drafts_of(
        {
            s.id: _merge(s, rule_findings.get(s.id, []), agent_findings.get(s.id, []))
            for s in sources
        }
    )
    all_evidence = evidence_by_skill(drafts)
    # The rules judge what is a fact; the rest goes to the Evidence Agent (D-049).
    for_agent = {
        skill_id: agent_items
        for skill_id, items in sorted(all_evidence.items())
        if (agent_items := [i for i in items if not rules_decide(i.type, i.location)])
    }

    # Plan 2: the Evidence Agent on every skill with something to read, in batches.
    judged: PlanResult | None = None
    if for_agent:
        # Over MAX_PLAN_STEPS batches, the rest are judged by the rules (below).
        batches = batches_of(for_agent)[:MAX_PLAN_STEPS]
        judged = run_plan(
            Plan(
                steps=tuple(
                    PlanStep(
                        id=f"judge_{k}",
                        agent="evidence",
                        task="judge_skills",
                        expected_schema="evidence_batch_v1",
                        context=evidence_context({s: for_agent[s] for s in batch}),
                        optional=True,  # a failed batch falls back to the rules
                    )
                    for k, batch in enumerate(batches, start=1)
                )
            ),
            context={},
            language=language,
            runners={"evidence": evidence_runner(llm)},
            budget=budget,
            run_id=run_id,
            on_step=on_step,
            retry=retry,
        )

    links: dict[str, list[JudgedLink]] = {}
    for batch in judged.results.values() if judged else []:
        for skill_id, skill in _BatchResult.model_validate(batch).skills.items():
            links[skill_id] = skill.judgements

    judged_by_rules: list[str] = []
    if judged is not None and judged.status in GOOD_ENDINGS:
        if links:
            for skill_id in for_agent.keys() - links.keys():
                links[skill_id] = rules_judgements(for_agent[skill_id])
                judged_by_rules.append(skill_id)
        else:
            judged = _as_failed(judged)  # the agent judged nothing: nothing to add
    for skill_id, items in all_evidence.items():
        fixed = [i for i in items if rules_decide(i.type, i.location)]
        if fixed:
            links[skill_id] = links.get(skill_id, []) + rules_judgements(fixed)
    return AgentProfileRun(
        outcome=combine_plans(run_id, found, judged),
        drafts=drafts,
        links=links,
        judged_by_rules=tuple(sorted(judged_by_rules)),
    )


def batches_of(evidence_by_skill: Mapping[str, list[EvidenceItem]]) -> list[list[str]]:
    """The skill ids, in order, in groups of at most `BATCH_SIZE` skills and about
    `BATCH_PIECES` pieces of evidence."""
    batches: list[list[str]] = []
    pieces = 0
    for skill_id, items in evidence_by_skill.items():
        full = pieces + len(items) > BATCH_PIECES
        if not batches or full or len(batches[-1]) == BATCH_SIZE:
            batches.append([])
            pieces = 0
        batches[-1].append(skill_id)
        pieces += len(items)
    return batches


def _as_failed(result: PlanResult) -> PlanResult:
    """Plan 2 with every batch failed: a failed run, ended by its first batch."""
    return result.model_copy(
        update={"status": "failed", "failed_step": result.failed_optional[0], "failed_optional": []}
    )


class _FindResult(BaseModel):
    """A Profile Agent step's result (app/agents/profile.py), the part used here."""

    findings: list[ProfileFinding]


class _SkillJudgements(BaseModel):
    judgements: list[JudgedLink]


class _BatchResult(BaseModel):
    """An Evidence Agent step's result (app/agents/evidence.py), the part used here."""

    skills: dict[str, _SkillJudgements]


@dataclass(frozen=True)
class _Inputs:
    """What the run reads before any agent works: plain values, no database objects."""

    sources: list[AgentSource]
    rule_findings: dict[uuid.UUID, list[Finding]]
    catalogue: SkillCatalogue
    fingerprint: str
    read_as: dict[uuid.UUID, str]
    """Each source's own fingerprint, to notice one that changes during the run."""


def _read_inputs(session: Session, user_id: uuid.UUID) -> _Inputs:
    rows = sources_of(session, user_id)
    return _Inputs(
        sources=[
            AgentSource(
                id=row.id,
                kind=row.kind,
                text=row.text or "",
                language=row.language,
                project_id=row.manual_project_id,
            )
            for row in rows
        ],
        rule_findings=source_findings(session, rows),
        catalogue=load_catalogue(session),
        fingerprint=sources_fingerprint(rows),
        read_as={row.id: sources_fingerprint([row]) for row in rows},
    )


def _merge(source: AgentSource, rules: list[Finding], agent: list[ProfileFinding]) -> list[Finding]:
    """The rules' findings, plus the agent's for (skill, type) pairs the rules missed."""
    out = [f.model_copy(deep=True) for f in rules]
    covered = {(skill_id, f.type) for f in out for skill_id in f.skill_ids}
    by_quote = {(f.type, f.quote): f for f in out}
    for a in agent:
        if (a.skill_id, a.evidence_type) in covered:
            continue
        covered.add((a.skill_id, a.evidence_type))
        same = by_quote.get((a.evidence_type, a.quote))
        if same is not None:
            same.skill_ids.append(a.skill_id)
            continue
        finding = Finding(
            type=a.evidence_type,
            quote=a.quote,
            location=_location(source, a),
            language=quote_language(a.quote, source.language),
            skill_ids=[a.skill_id],
        )
        out.append(finding)
        by_quote[(finding.type, finding.quote)] = finding
    return out


def _location(source: AgentSource, finding: ProfileFinding) -> dict[str, JsonValue]:
    """Same shape as the rule finders' (`section` + `line`, or `project_id` + `line`)."""
    at = source.text.find(finding.quote.removesuffix("…"))
    line = source.text[:at].count("\n") + 1 if at >= 0 else None
    if source.kind == "manual_project":
        return {"project_id": str(source.project_id), "line": line}
    if source.kind == "portfolio":
        return {"heading": finding.section, "line": line}
    return {"section": finding.section, "line": line}
