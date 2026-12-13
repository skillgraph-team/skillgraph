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
   Self-test results (M11.8, D-040) come from the rules too, and are never sent to an
   agent: step 4 skips them and adds the rules' judgement (`rules_only`). So does a
   certificate whose credential link was checked or didn't match (D-043, M12.9): the check
   is a fact, not a reading.
4. Plan 2, one optional step per batch of `BATCH_SIZE` skills: the Evidence Agent (M6.3)
   judges each skill's evidence, one call per skill. A batch that still fails after its
   retries falls back to the rules' judgement (`judge`, as System A) for its skills, so
   the run ends `partial` instead of losing the whole profile (issue #138). Those skills
   are listed in the run's result as `judged_by_rules`. If every batch fails, the agent
   judged nothing, and the run fails as before.
5. Only if both plans ended well (succeeded or partial): save everything in one go
   (app/services/agent_profile.py) and keep the changes since the last build as the
   run's result (`GET /runs/{id}` → `result`). A failed or stopped run saves nothing,
   so the previous profile stays as it was.

Both plans share one run budget (`LIMITS`) and the run's id, and every step is saved to
the run log as it ends (M5.7).
"""

import uuid
from collections import defaultdict
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import date

from pydantic import BaseModel, JsonValue
from sqlalchemy import func, select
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
from app.agents.runtime.messages import AgentMessage
from app.agents.runtime.orchestrator import (
    Plan,
    PlanResult,
    PlanStep,
    RetryPolicy,
    Runner,
    RunStatus,
    StepCallback,
    combine_plans,
    run_plan,
)
from app.config import get_settings
from app.db.models import Profile, Skill, Source, User
from app.db.values import CV_KINDS, Language
from app.llm.client import LLMClient
from app.llm.factory import build_provider
from app.llm.types import Provider
from app.services import run_log, usage
from app.services.agent_profile import EvidenceDraft, JudgedLink, save_agent_profile
from app.services.background_runs import Workflow, WorkflowContext
from app.services.certificate_evidence import certificate_findings
from app.services.confirmation_evidence import confirmation_findings
from app.services.cv_evidence import cv_findings
from app.services.experience_evidence import experience_findings
from app.services.portfolio_evidence import portfolio_findings
from app.services.project_evidence import project_findings
from app.services.repo_evidence import repo_findings
from app.services.self_test_evidence import self_test_findings
from app.services.skill_profile import SkillListNotLoadedError
from app.skills.findings import Finding
from app.skills.index import load_index
from app.skills.judge import judge
from app.skills.matching import quote_language

BATCH_SIZE = 8
"""Skills judged per plan step: keeps the plan under its step limit (20) for up to 160
skills, and a retry repeats at most 8 calls."""
LIMITS = RunLimits(max_llm_calls=150, max_tokens=600_000, max_seconds=900)
"""One call per text source plus one per skill, with room for repairs and retries. 900 s
fits ~40 skills on the local model (~5 s a call); Gemini's ~95 s a call won't fit a big
profile, and the run stops with `max_time` (the free tier is the fallback's job)."""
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
            changes = save_agent_profile(
                session,
                user,
                source_ids=[s.id for s in inputs.sources],
                drafts=run.drafts,
                judged=run.links,
                run_id=ctx.run_id,
                judged_by_rules=run.judged_by_rules,
            )
            run_log.set_result(session, ctx.run_id, changes.model_dump(mode="json"))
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
    found (with its draft id), and the Evidence Agent's judgements per skill."""

    outcome: PlanResult
    drafts: list[EvidenceDraft]
    links: dict[str, list[JudgedLink]]
    judged_by_rules: tuple[str, ...] = ()
    """Skills whose Evidence Agent batch failed, judged by the rules instead."""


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
    # Plan 1: the Profile Agent on every CV and typed project.
    text_sources = [s for s in sources if s.kind in TEXT_KINDS and s.text]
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

    drafts = _drafts(sources, rule_findings, agent_findings)
    all_evidence = _evidence_by_skill(drafts)
    # Self-test and assessment evidence, and checked certificate links, are judged from the
    # facts alone, never by an agent (D-040, D-043): the rest goes to the Evidence Agent.
    evidence_by_skill = {
        skill_id: agent_items
        for skill_id, items in all_evidence.items()
        if (agent_items := [i for i in items if not rules_only(i)])
    }

    # Plan 2: the Evidence Agent on every skill, in batches.
    judged: PlanResult | None = None
    skill_ids = sorted(evidence_by_skill)
    if skill_ids:
        batches = [skill_ids[i : i + BATCH_SIZE] for i in range(0, len(skill_ids), BATCH_SIZE)]
        judged = run_plan(
            Plan(
                steps=tuple(
                    PlanStep(
                        id=f"judge_{k}",
                        agent="evidence",
                        task="judge_skills",
                        expected_schema="evidence_batch_v1",
                        context={
                            "skills": [evidence_context(s, evidence_by_skill[s]) for s in batch]
                        },
                        optional=True,  # a failed batch falls back to the rules
                    )
                    for k, batch in enumerate(batches, start=1)
                )
            ),
            context={},
            language=language,
            runners={"evidence": _batch_runner(llm)},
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
    if judged is not None and judged.status == "partial":
        failed = set(judged.failed_optional)
        if len(failed) == len(batches):
            judged = _as_failed(judged)  # the agent judged nothing: nothing to add
        else:
            for k, batch_ids in enumerate(batches, start=1):
                if f"judge_{k}" in failed:
                    for skill_id in batch_ids:
                        links[skill_id] = _rules_judgements(evidence_by_skill[skill_id])
                        judged_by_rules.append(skill_id)
    for skill_id, items in all_evidence.items():
        fixed = [i for i in items if rules_only(i)]
        if fixed:
            links[skill_id] = links.get(skill_id, []) + _rules_judgements(fixed)
    return AgentProfileRun(
        outcome=combine_plans(run_id, found, judged),
        drafts=drafts,
        links=links,
        judged_by_rules=tuple(judged_by_rules),
    )


RULES_ONLY_TYPES = frozenset({"self_test", "assessment"})
"""Evidence types no agent ever judges (D-040): the result alone decides."""
CHECKED_LINK = frozenset({"checked", "mismatch"})


def rules_only(item: EvidenceItem) -> bool:
    """Evidence no agent judges: self-tests and confirmations (D-040), and a certificate
    whose credential link was checked or didn't match (D-043): a fact from the check."""
    if item.type in RULES_ONLY_TYPES:
        return True
    return item.type == "certificate" and item.location.get("link_status") in CHECKED_LINK


def _rules_judgements(items: list[EvidenceItem]) -> list[JudgedLink]:
    """System A's judgement of each piece (app/skills/judge.py), with no explanation."""
    out = []
    for item in items:
        judged = judge(item.type, item.quote, item.location)
        out.append(
            JudgedLink(
                evidence_id=item.evidence_id,
                judgement=judged.judgement,
                reason_code=judged.reason_code,
            )
        )
    return out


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
    """An Evidence Agent batch step's result (`_batch_runner`)."""

    skills: dict[str, _SkillJudgements]


class _Inputs:
    """What the run reads before any agent works: plain values, no database objects."""

    def __init__(self, session: Session, user_id: uuid.UUID) -> None:
        if not session.scalar(select(func.count()).select_from(Skill)):
            raise SkillListNotLoadedError
        self.catalogue = load_catalogue(session)
        index = load_index(session)
        username = session.scalar(select(Profile.github_username).where(Profile.user_id == user_id))
        rows = list(
            session.scalars(
                select(Source)
                .where(Source.user_id == user_id)
                .order_by(Source.created_at, Source.id)
            )
        )
        self.sources = [
            AgentSource(
                id=row.id,
                kind=row.kind,
                text=row.text or "",
                language=row.language,
                project_id=row.manual_project_id,
            )
            for row in rows
        ]
        self.rule_findings: dict[uuid.UUID, list[Finding]] = {}
        today = date.today()
        for row in rows:
            if row.kind in CV_KINDS:
                self.rule_findings[row.id] = cv_findings(row, index)
            elif row.kind == "manual_project":
                self.rule_findings[row.id] = project_findings(session, row, index)
            elif row.kind == "manual_experience":
                # Typed experience (M4.11): the rules find its skills and the Evidence
                # Agents judge them, like a repo's; it isn't sent to the Profile Agent.
                self.rule_findings[row.id] = experience_findings(session, row, index)
            elif row.kind == "portfolio":
                # A portfolio (M12.4): the rules find its skills, the Evidence Agents judge
                # them; the Profile Agent reading it is M12.9.
                self.rule_findings[row.id] = portfolio_findings(row, index)
            elif row.kind == "certificate":
                # An uploaded certificate (M12.2): the rules find its skills, the Evidence
                # Agents judge them (a claim type either way).
                self.rule_findings[row.id] = certificate_findings(row, index)
            elif row.kind == "github_repo":
                self.rule_findings[row.id] = repo_findings(
                    row, index, github_username=username, today=today
                )
            elif row.kind == "self_test":
                # Self-test results (M11.8, D-040): kept, judged by the rules only.
                self.rule_findings[row.id] = self_test_findings(session, row)
            elif row.kind == "confirmation":
                # A person's confirmation (M11.12, D-040): judged by the rules only.
                self.rule_findings[row.id] = confirmation_findings(row)


def _read_inputs(session: Session, user_id: uuid.UUID) -> _Inputs:
    return _Inputs(session, user_id)


def _drafts(
    sources: list[AgentSource],
    rule_findings: Mapping[uuid.UUID, list[Finding]],
    agent_findings: Mapping[uuid.UUID, list[ProfileFinding]],
) -> list[EvidenceDraft]:
    drafts: list[EvidenceDraft] = []
    for source in sources:
        merged = _merge(source, rule_findings.get(source.id, []), agent_findings.get(source.id, []))
        for finding in merged:
            drafts.append(
                EvidenceDraft(draft_id=f"e{len(drafts) + 1}", source_id=source.id, finding=finding)
            )
    return drafts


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


def _evidence_by_skill(drafts: list[EvidenceDraft]) -> dict[str, list[EvidenceItem]]:
    by_skill: dict[str, list[EvidenceItem]] = defaultdict(list)
    for d in drafts:
        item = EvidenceItem(
            evidence_id=d.draft_id,
            source_id=str(d.source_id),
            type=d.finding.type,
            quote=d.finding.quote,
            language=d.finding.language,
            location=d.finding.location,
        )
        for skill_id in d.finding.skill_ids:
            by_skill[skill_id].append(item)
    return by_skill


def _batch_runner(llm: LLMClient) -> Runner:
    """One plan step = a batch of skills; the Evidence Agent runs once per skill."""
    judge = evidence_runner(llm)

    def run(message: AgentMessage) -> dict[str, JsonValue]:
        skills = message.context["skills"]
        assert isinstance(skills, list)
        out: dict[str, JsonValue] = {}
        for skill_context in skills:
            assert isinstance(skill_context, dict)
            one = AgentMessage(
                parent_task_id=message.task_id,
                sender="orchestrator",
                recipient="evidence",
                task="judge_skill",
                expected_schema="evidence_judgements_v1",
                context=skill_context,
                language=message.language,
            ).start()
            out[str(skill_context["skill_id"])] = judge(one)
        return {"skills": out}

    return run
