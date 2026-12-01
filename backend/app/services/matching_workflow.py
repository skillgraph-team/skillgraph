"""Matching one profile with one posting, System C (M7.5): the rules compare, the Evidence
Agent takes a second look at weakly supported required skills, and the Matching Agent
gives the category and the explanation. Database-free; the Matching API (M7.6) reads the
inputs and saves the result, and the evaluation runs it on the labeled pairs
(`python -m eval.match --system agents`).

    run = match_with_agents(skills, posting, parents=..., catalogue=..., llm=..., ...)
    run.result      # the Matching Agent's checked answer (app/agents/matching.py)
    run.rechecked   # the skills the Evidence Agent looked at again, before and after
    run.outcome     # both plans as one PlanResult, for the run log

How it works, step by step:
1. The rule-based matcher (`match_posting`, M7.3) compares the posting's skill
   requirements with the profile's skills.
2. Plan 1, only if some **required** skill is `to_strengthen` (present, but unverified or
   with low confidence): one optional step per such skill, at most `MAX_RECHECKS`, where
   the Evidence Agent (M6.3) judges that skill's evidence again; for a requirement
   covered by a narrower skill, that narrower skill. Its status and confidence replace
   the profile's, up or down (the evidence model's rules still apply, `compute`). A
   step that fails keeps the old values.
3. The rules compare again with the re-checked skills.
4. Plan 2, one optional step: the Matching Agent writes the category and explanation.
   If it fails after its retries, the result is the rules' (`explained_by: "rules"`,
   codes instead of sentences) and the run ends `partial`.

Both plans share the run's budget (`LIMITS`) and id. A run limit reached in plan 1 stops
the run (`stopped`, no result).

In the app (M7.6), `match_opportunity_workflow(opportunity_id)` is the background run
started by `POST /matches/{opportunity_id}/agent-run`: it reads the user's profile and the
posting (app/services/matches.py), runs `match_with_agents` in the user's language, and
saves the result as the user's match for that posting, with the run's id. A run that
stopped on a limit saves nothing, so the previous match stays.
"""

import uuid
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass

from pydantic import BaseModel, JsonValue

from app.agents.evidence import evidence_context, evidence_runner
from app.agents.matching import (
    MatchSkill,
    background_of,
    matching_context,
    matching_runner,
    rules_result,
)
from app.agents.profile import SkillCatalogue, load_catalogue
from app.agents.runtime.limits import RunBudget, RunLimits
from app.agents.runtime.orchestrator import (
    Plan,
    PlanResult,
    PlanStep,
    RetryPolicy,
    StepCallback,
    combine_plans,
    run_plan,
)
from app.config import get_settings
from app.db.models import User
from app.db.values import Confidence, Language, Status
from app.llm.client import LLMClient
from app.llm.factory import build_provider
from app.llm.types import Provider
from app.opportunities.requirements import PostingRequirements
from app.services import run_log
from app.services.background_runs import Workflow, WorkflowContext
from app.services.matches import (
    posting_for_matching,
    profile_for_matching,
    save_match,
    skill_parents,
)
from app.skills.posting_match import MatchResult, ProfileSkill, match_posting

MAX_RECHECKS = 5
"""Weak required skills re-checked per match; a posting rarely has more than 5."""
LIMITS = RunLimits(max_llm_calls=30, max_tokens=150_000, max_seconds=300)
"""Up to 5 re-checks and one explanation, each with a repair and retries."""


@dataclass(frozen=True)
class PostingInput:
    """The posting as matching needs it: plain values, no database objects."""

    title: str
    text: str
    requirements: PostingRequirements


class Recheck(BaseModel):
    skill_id: str
    before_status: Status
    before_confidence: Confidence
    after_status: Status
    after_confidence: Confidence


@dataclass(frozen=True)
class AgentMatchRun:
    outcome: PlanResult
    result: dict[str, JsonValue] | None
    """None only if the run stopped on a limit."""
    rules: MatchResult
    """The rules' comparison after the re-checks: what the agent started from."""
    rechecked: list[Recheck]


def match_with_agents(
    skills: Sequence[MatchSkill],
    posting: PostingInput,
    *,
    parents: Mapping[str, set[str]],
    catalogue: SkillCatalogue,
    llm: LLMClient,
    budget: RunBudget,
    language: Language,
    run_id: uuid.UUID,
    on_step: StepCallback | None = None,
    retry: RetryPolicy | None = None,
    step_prefix: str = "",
) -> AgentMatchRun:
    """`step_prefix` goes before every step id (e.g. "m1_"), so several matches in one
    run (the "Find internships" workflow, M8.3) keep their step ids apart."""
    by_id = {s.skill_id: s for s in skills}
    first = _rules(by_id, posting, parents)

    # Plan 1: a second look at weakly supported required skills.
    to_check: list[str] = []
    for m in first.details.to_strengthen:
        target = m.via or m.skill_id
        if m.importance == "required" and target not in to_check and by_id[target].evidence:
            to_check.append(target)
    to_check = to_check[:MAX_RECHECKS]
    checked: PlanResult | None = None
    rechecked: list[Recheck] = []
    if to_check:
        checked = run_plan(
            Plan(
                steps=tuple(
                    PlanStep(
                        id=f"{step_prefix}recheck_{k}",
                        agent="evidence",
                        task="judge_skill",
                        expected_schema="evidence_judgements_v1",
                        context=evidence_context(skill_id, by_id[skill_id].evidence),
                        optional=True,  # a failed re-check keeps the old values
                    )
                    for k, skill_id in enumerate(to_check, start=1)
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
        if checked.status == "stopped":
            return AgentMatchRun(outcome=checked, result=None, rules=first, rechecked=[])
        for k, skill_id in enumerate(to_check, start=1):
            judged = checked.results.get(f"{step_prefix}recheck_{k}")
            if judged is None:
                continue
            new = _Judged.model_validate(judged)
            old = by_id[skill_id]
            rechecked.append(
                Recheck(
                    skill_id=skill_id,
                    before_status=old.status,
                    before_confidence=old.confidence,
                    after_status=new.status,
                    after_confidence=new.confidence,
                )
            )
            by_id[skill_id] = old.model_copy(
                update={"status": new.status, "confidence": new.confidence}
            )

    # Plan 2: the Matching Agent, starting from the rules' comparison after the re-checks.
    rules = _rules(by_id, posting, parents) if rechecked else first
    context = matching_context(
        title=posting.title,
        text=posting.text,
        rules=rules,
        requirements=posting.requirements,
        skills=by_id,
        catalogue=catalogue,
        background=background_of(list(by_id.values())),
    )
    explained = run_plan(
        Plan(
            steps=(
                PlanStep(
                    id=f"{step_prefix}explain",
                    agent="matching",
                    task="explain_match",
                    expected_schema="match_explanation_v1",
                    context=context,
                    optional=True,  # a failed explanation falls back to the rules
                ),
            )
        ),
        context={},
        language=language,
        runners={"matching": matching_runner(llm)},
        budget=budget,
        run_id=run_id,
        on_step=on_step,
        retry=retry,
    )
    outcome = combine_plans(run_id, checked, explained)
    if explained.status == "stopped":
        return AgentMatchRun(outcome=outcome, result=None, rules=rules, rechecked=rechecked)
    result = explained.results.get(f"{step_prefix}explain") or rules_result(rules, context)
    return AgentMatchRun(outcome=outcome, result=result, rules=rules, rechecked=rechecked)


class _Judged(BaseModel):
    """An Evidence Agent step's result (app/agents/evidence.py), the part used here."""

    status: Status
    confidence: Confidence


def _rules(
    by_id: Mapping[str, MatchSkill], posting: PostingInput, parents: Mapping[str, set[str]]
) -> MatchResult:
    profile = [
        ProfileSkill(skill_id=s.skill_id, status=s.status, confidence=s.confidence)
        for s in by_id.values()
    ]
    return match_posting(profile, posting.requirements, parents=parents)


def match_opportunity_workflow(
    opportunity_id: uuid.UUID, provider_factory: Callable[[], Provider] | None = None
) -> Workflow:
    """The background run for one posting. `provider_factory` gives the LLM provider
    (default: the configured list); tests pass a fake one."""
    make_provider = provider_factory or (lambda: build_provider(get_settings()))
    return Workflow(
        name="match_opportunity",
        system="multi_agent",
        run=lambda ctx: _run(ctx, opportunity_id, make_provider()),
    )


def _run(ctx: WorkflowContext, opportunity_id: uuid.UUID, provider: Provider) -> PlanResult:
    with ctx.session_factory() as session:
        user = session.get(User, ctx.user_id)
        assert user is not None, "the run's user exists while it starts"
        skills = profile_for_matching(session, user)
        posting = posting_for_matching(session, opportunity_id, "multi_agent")
        parents = skill_parents(session)
        catalogue = load_catalogue(session)

    budget = RunBudget(LIMITS)
    run = match_with_agents(
        skills,
        PostingInput(title=posting.title, text=posting.text, requirements=posting.requirements),
        parents=parents,
        catalogue=catalogue,
        llm=budget.client(provider),
        budget=budget,
        language=ctx.language,
        run_id=ctx.run_id,
        on_step=ctx.on_step,
    )
    if run.result is None:
        return run.outcome
    with ctx.session_factory() as session:
        if session.get(User, ctx.user_id) is None:  # the account was deleted during the run
            return run.outcome
        save_match(
            session,
            ctx.user_id,
            opportunity_id,
            result=run.result,
            requirements=posting.requirements,
            score=run.rules.score,
            produced_by="multi_agent",
            language=ctx.language,
            agent_run_id=ctx.run_id,
            rechecked=[r.model_dump() for r in run.rechecked],
        )
        run_log.set_result(
            session,
            ctx.run_id,
            {
                "opportunity_id": str(opportunity_id),
                "category": run.result["category"],
                "explained_by": run.result["explained_by"],
            },
        )
        session.commit()
    return run.outcome
