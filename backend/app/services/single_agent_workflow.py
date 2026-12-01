"""The "Find internships" workflow of System B (M8.5): the same job as System C's
(app/services/find_internships_workflow.py), done by one agent. Started with
`POST /runs {"workflow": "find_internships_single"}`; the result is the same report
(`InternshipReport`), so the same screens and the evaluation read both.

    run = find_internships_single(skills, postings, parents=..., catalogue=..., llm=..., ...)
    run.report     # InternshipReport, None if the run stopped on a limit
    run.matched    # what to save for each match

How it works, step by step (the agent gets the user's language):
1. Rank (rules, no LLM): the same ranking as System C (`rank_postings`), with the rules'
   reading of every posting: System B never uses System C's reading. Keep the best
   `MAX_MATCHES`.
2. For each one, a one-step plan: the single agent (app/agents/single.py) reads the
   posting, re-checks the weak evidence, matches and explains, and writes the next steps,
   in one answer, which System C's own checks then make safe (`check_single`). The step
   is optional: if it fails after its retries, that posting gets the rules' result for
   every part (`rules_single_result`), and the run is `partial`.
3. The report: the matches, strongest first, as System C's.

Same budget (`LIMITS`), same retries and the same run log as System C. Differences, on
purpose (D-037): one LLM call per posting instead of up to 7, and the shortlist comes from
the rules' reading only (System C reads 5 postings, then picks 3). A run that stops on
a limit saves nothing. The service saves each match as `produced_by: "single_agent"`; the
requirements the agent read are not saved (it reads them again each time, as part of its
one answer).
"""

import uuid
from collections.abc import Callable, Sequence
from dataclasses import dataclass

from app.agents.matching import MatchSkill
from app.agents.profile import SkillCatalogue, load_catalogue
from app.agents.runtime.limits import RunBudget
from app.agents.runtime.orchestrator import (
    Plan,
    PlanResult,
    PlanStep,
    RetryPolicy,
    StepCallback,
    combine_plans,
    run_plan,
)
from app.agents.single import (
    TASK,
    SingleResult,
    rules_single_result,
    single_context,
    single_runner,
)
from app.config import get_settings
from app.db.models import User
from app.db.values import Language
from app.llm.client import LLMClient
from app.llm.factory import build_provider
from app.llm.types import Provider
from app.services import run_log
from app.services.background_runs import Workflow, WorkflowContext
from app.services.find_internships_workflow import (
    LIMITS,
    MAX_MATCHES,
    InternshipReport,
    PostingCandidate,
    ReportMatch,
    posting_candidates,
    rank_postings,
)
from app.services.matches import (
    CATEGORY_ORDER,
    profile_for_matching,
    save_match,
    skill_parents,
)
from app.skills.posting_match import ProfileSkill
from app.skills.resources import Resource, read_resources

WORKFLOW = "find_internships_single"


@dataclass(frozen=True)
class SingleMatched:
    posting: PostingCandidate
    result: SingleResult
    by_agent: bool
    """False when the agent failed and the rules gave every part."""


@dataclass(frozen=True)
class SingleRun:
    outcome: PlanResult
    report: InternshipReport | None
    matched: list[SingleMatched]


def find_internships_single(
    skills: Sequence[MatchSkill],
    postings: Sequence[PostingCandidate],
    *,
    parents: dict[str, set[str]],
    catalogue: SkillCatalogue,
    llm: LLMClient,
    budget: RunBudget,
    language: Language,
    run_id: uuid.UUID,
    on_step: StepCallback | None = None,
    retry: RetryPolicy | None = None,
    resources: Sequence[Resource] | None = None,
) -> SingleRun:
    """Steps 1-3 above, without a database. `postings` with the rules' requirements."""
    every = list(resources) if resources is not None else read_resources()
    profile = [
        ProfileSkill(skill_id=s.skill_id, status=s.status, confidence=s.confidence) for s in skills
    ]
    plans: list[PlanResult | None] = []
    matched: list[SingleMatched] = []
    for k, p in enumerate(rank_postings(postings, profile, parents)[:MAX_MATCHES], start=1):
        inputs = {
            "title": p.title,
            "text": p.text,
            "skills": skills,
            "parents": parents,
            "catalogue": catalogue,
        }
        step_id = f"posting_{k}"
        done = run_plan(
            Plan(
                steps=(
                    PlanStep(
                        id=step_id,
                        agent="single_agent",
                        task=TASK,
                        expected_schema="single_result_v1",
                        context=single_context(
                            **inputs,  # type: ignore[arg-type]
                            requirements=p.requirements,
                            language=language,
                            resources=every,
                        ),
                        optional=True,  # a failed answer gives the rules' result
                    ),
                )
            ),
            context={},
            language=language,
            runners={
                "single_agent": single_runner(
                    llm,
                    **inputs,  # type: ignore[arg-type]
                    requirements=p.requirements,
                    resources=every,
                )
            },
            budget=budget,
            run_id=run_id,
            on_step=on_step,
            retry=retry,
        )
        plans.append(done)
        if done.status == "stopped":
            return SingleRun(outcome=combine_plans(run_id, *plans), report=None, matched=[])
        answer = done.results.get(step_id)
        if answer is not None:
            result, by_agent = SingleResult.model_validate(answer), True
        else:
            result = rules_single_result(
                **inputs,  # type: ignore[arg-type]
                rules_requirements=p.requirements,
                language=language,
                resources=every,
            )
            by_agent = False
        matched.append(SingleMatched(posting=p, result=result, by_agent=by_agent))

    report = [_report_match(m) for m in matched]
    report.sort(key=lambda m: (CATEGORY_ORDER.get(m.category, 9), -(m.score or 0), m.title))
    return SingleRun(
        outcome=combine_plans(run_id, *plans),
        report=InternshipReport(
            language=language,
            postings_considered=len(postings),
            read_by_agent=[
                str(m.posting.id) for m in matched if m.result.requirements_by == "single_agent"
            ],
            matches=report,
        ),
        matched=matched,
    )


def _report_match(m: SingleMatched) -> ReportMatch:
    r = m.result
    return ReportMatch(
        opportunity_id=str(m.posting.id),
        title=m.posting.title,
        category=str(r.match["category"]),
        score=r.score,
        requirements_by=r.requirements_by,
        explained_by=str(r.match["explained_by"]),
        headline=r.match.get("headline"),
        rechecked=[x.model_dump() for x in r.rechecked],
        gaps=r.gaps,
        recommendations=r.recommendations,
        advised_by=("agent" if m.by_agent else "rules") if r.gaps else None,
    )


# --- the background run --------------------------------------------------------------------


def find_internships_single_workflow(
    provider_factory: Callable[[], Provider] | None = None,
) -> Workflow:
    """`provider_factory` gives the LLM provider for one run (default: the configured
    list); tests pass a fake one."""
    make_provider = provider_factory or (lambda: build_provider(get_settings()))
    return Workflow(
        name=WORKFLOW,
        system="single_agent",
        run=lambda ctx: _run(ctx, make_provider()),
    )


def _run(ctx: WorkflowContext, provider: Provider) -> PlanResult:
    with ctx.session_factory() as session:
        user = session.get(User, ctx.user_id)
        assert user is not None, "the run's user exists while it starts"
        skills = profile_for_matching(session, user)
        postings = posting_candidates(session, "rules")
        parents = skill_parents(session)
        catalogue = load_catalogue(session)

    budget = RunBudget(LIMITS)
    run = find_internships_single(
        skills,
        postings,
        parents=parents,
        catalogue=catalogue,
        llm=budget.client(provider),
        budget=budget,
        language=ctx.language,
        run_id=ctx.run_id,
        on_step=ctx.on_step,
    )
    if run.report is None:
        return run.outcome
    with ctx.session_factory() as session:
        if session.get(User, ctx.user_id) is None:  # the account was deleted during the run
            return run.outcome
        for m in run.matched:
            save_match(
                session,
                ctx.user_id,
                m.posting.id,
                result=m.result.match,
                requirements=m.result.requirements,
                score=m.result.score,
                produced_by="single_agent",
                language=ctx.language,
                agent_run_id=ctx.run_id,
                rechecked=[r.model_dump() for r in m.result.rechecked],
                recommendations=[r.model_dump(mode="json") for r in m.result.recommendations],
            )
        run_log.set_result(session, ctx.run_id, run.report.model_dump(mode="json"))
        session.commit()
    return run.outcome
