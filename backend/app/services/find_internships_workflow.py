"""The "Find internships" workflow (M8.3), System C: the example of PROJECT_REPORT.md §5.2,
started by one request (`POST /runs {"workflow": "find_internships"}`, M5.7) and ending
with one combined report, the run's result (`GET /runs/{id}` → `result`).

    run = find_internships(skills, postings, parents=..., catalogue=..., llm=..., ...)
    run.report     # InternshipReport: the best matches, their gaps and next steps
    run.read       # requirements the Opportunity Agent read this run, by posting
    run.matched    # what to save for each match
    run.outcome    # every plan as one PlanResult, for the run log

How it works, step by step (every agent gets the user's language):
1. Rank (rules, no LLM): match the profile with every posting that has requirements,
   with the best set there is (the Opportunity Agent's, else the rules'), and keep the
   best `MAX_READS`: strongest category first, then the higher score.
2. Plan 1, Opportunity Agent: one optional step per kept posting the agent hasn't read
   yet. A reading that fails keeps the rules' requirements for that posting.
3. Rank those postings again with what the agent read, and keep the best `MAX_MATCHES`.
4. Match each one with the agents (`match_with_agents`, M7.5): the Evidence Agent
   re-checks weak required skills, then the Matching Agent explains. Step ids get a
   prefix per posting (`m1_explain`, `m2_recheck_1`, ...).
5. Gap analysis (M8.1) of each match, then Plan 2, Development Agent: one optional step
   per match with gaps (M8.2). A step that fails gives the rules' recommendations (the
   gaps' resources, no sentences).
6. The report: the matches, strongest first, each with its gaps and next steps.

Any optional step that failed makes the run `partial`; the report is still complete. A
run limit reached anywhere stops the run (`stopped`): no report, and the service saves
nothing, so the previous matches stay. All plans share one budget (`LIMITS`) and the
run's id.

In the app, `find_internships_workflow()` is the background run: it reads the inputs,
runs `find_internships`, and saves in one go the requirements the agent read (shared by
every user: a posting is read once), each match with its next steps, and the report.
"""

import uuid
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Any, Literal

from pydantic import BaseModel, JsonValue
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.development import (
    FinalRecommendation,
    development_context,
    development_runner,
    rules_recommendations,
)
from app.agents.matching import FinalSkill, MatchSkill
from app.agents.opportunity import opportunity_context, opportunity_runner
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
from app.db.models import Opportunity, User
from app.db.values import Language, System
from app.llm.client import LLMClient
from app.llm.factory import build_provider
from app.llm.types import Provider
from app.opportunities.requirements import PostingRequirements
from app.opportunities.visibility import visible
from app.services import run_log
from app.services.background_runs import Workflow, WorkflowContext
from app.services.matches import (
    CATEGORY_ORDER,
    NoRequirementsError,
    posting_for_matching,
    profile_for_matching,
    save_match,
    skill_parents,
)
from app.services.matching_workflow import AgentMatchRun, PostingInput, Recheck, match_with_agents
from app.services.opportunities import requirements_of
from app.services.opportunity_requirements import save_requirements
from app.skills.gaps import Gap, analyse_gaps
from app.skills.posting_match import ProfileSkill, match_posting
from app.skills.resources import Resource

MAX_READS = 5
"""Best-ranked postings the Opportunity Agent may read in one run (only unread ones)."""
MAX_MATCHES = 3
"""Postings matched by the agents and advised on: the report's matches."""
LIMITS = RunLimits(max_llm_calls=80, max_tokens=600_000, max_seconds=900)
"""5 readings + 3 × (5 re-checks + 1 explanation) + 3 advice = 26 calls at most without
repairs or retries. A reading sends the whole skill list, so tokens are the larger cost."""


@dataclass(frozen=True)
class PostingCandidate:
    """A posting as the workflow sees it: plain values, no database objects."""

    id: uuid.UUID
    title: str
    text: str
    requirements: PostingRequirements
    read_by_agent: bool
    """True if `requirements` are the Opportunity Agent's, False if the rules'."""


class ReportMatch(BaseModel):
    opportunity_id: str
    title: str
    category: str
    score: float | None
    requirements_by: System
    """Who read the posting's requirements: `multi_agent` or `rules`."""
    explained_by: str
    """`agent`: `headline` is the Matching Agent's; `rules`: no sentence."""
    headline: str | None
    rechecked: list[Recheck]
    gaps: list[Gap]
    """Missing and weak skills, most important first (M8.1)."""
    recommendations: list[FinalRecommendation]
    """Next steps, one per gap given to the Development Agent (the 5 most important)."""
    advised_by: Literal["agent", "rules"] | None
    """None when the match has no gaps (nothing to advise)."""


class InternshipReport(BaseModel):
    """The run's result: what the report page (M8.4) shows."""

    language: Language
    postings_considered: int
    """Postings with requirements, all ranked by the rules."""
    read_by_agent: list[str]
    """Postings the Opportunity Agent read during this run."""
    matches: list[ReportMatch]
    """Strongest first."""


@dataclass(frozen=True)
class MatchedPosting:
    """One match to save: the posting (with the requirements used), the agents' match and
    its next steps."""

    posting: PostingCandidate
    match: AgentMatchRun
    recommendations: list[dict[str, Any]]


@dataclass(frozen=True)
class InternshipsRun:
    outcome: PlanResult
    report: InternshipReport | None
    """None only if the run stopped on a limit."""
    read: dict[uuid.UUID, PostingRequirements]
    matched: list[MatchedPosting]


def find_internships(
    skills: Sequence[MatchSkill],
    postings: Sequence[PostingCandidate],
    *,
    parents: Mapping[str, set[str]],
    catalogue: SkillCatalogue,
    llm: LLMClient,
    budget: RunBudget,
    language: Language,
    run_id: uuid.UUID,
    on_step: StepCallback | None = None,
    retry: RetryPolicy | None = None,
    resources: Sequence[Resource] | None = None,
) -> InternshipsRun:
    """Steps 1-6 above, without a database."""
    profile = [
        ProfileSkill(skill_id=s.skill_id, status=s.status, confidence=s.confidence) for s in skills
    ]
    plans: list[PlanResult | None] = []

    def stopped() -> InternshipsRun:
        return InternshipsRun(
            outcome=combine_plans(run_id, *plans), report=None, read={}, matched=[]
        )

    # 1-2. The Opportunity Agent reads the best-ranked postings it hasn't read yet.
    candidates = rank_postings(postings, profile, parents)[:MAX_READS]
    unread = [p for p in candidates if not p.read_by_agent]
    read: dict[uuid.UUID, PostingRequirements] = {}
    if unread:
        reading = run_plan(
            Plan(
                steps=tuple(
                    PlanStep(
                        id=f"read_{k}",
                        agent="opportunity",
                        task="extract_requirements",
                        expected_schema="posting_requirements_v1",
                        context=opportunity_context(p.text, catalogue),
                        optional=True,  # a failed reading keeps the rules' requirements
                    )
                    for k, p in enumerate(unread, start=1)
                )
            ),
            context={},
            language=language,
            runners={"opportunity": opportunity_runner(llm, catalogue)},
            budget=budget,
            run_id=run_id,
            on_step=on_step,
            retry=retry,
        )
        plans.append(reading)
        if reading.status == "stopped":
            return stopped()
        for k, p in enumerate(unread, start=1):
            answer = reading.results.get(f"read_{k}")
            if isinstance(answer, dict):
                read[p.id] = PostingRequirements.model_validate(answer["requirements"])
    candidates = [
        replace(p, requirements=read[p.id], read_by_agent=True) if p.id in read else p
        for p in candidates
    ]

    # 3-4. The best ones, matched by the agents (Evidence re-check, then Matching Agent).
    matched: list[tuple[PostingCandidate, AgentMatchRun]] = []
    for k, p in enumerate(rank_postings(candidates, profile, parents)[:MAX_MATCHES], start=1):
        match = match_with_agents(
            skills,
            PostingInput(title=p.title, text=p.text, requirements=p.requirements),
            parents=parents,
            catalogue=catalogue,
            llm=llm,
            budget=budget,
            language=language,
            run_id=run_id,
            on_step=on_step,
            retry=retry,
            step_prefix=f"m{k}_",
        )
        plans.append(match.outcome)
        if match.result is None:
            return stopped()
        matched.append((p, match))

    # 5. Gaps, then the Development Agent's next steps for each match with gaps.
    quotes = {e.evidence_id: e.quote for s in skills for e in s.evidence}
    gaps: list[list[Gap]] = []
    contexts: list[dict[str, JsonValue] | None] = []
    for p, match in matched:
        found = _gaps(match, p.requirements)
        gaps.append(found)
        contexts.append(
            development_context(
                title=p.title,
                gaps=found,
                catalogue=catalogue,
                language=language,
                evidence_quotes=quotes,
                resources=resources,
            )
            if found
            else None
        )
    advice: PlanResult | None = None
    if any(contexts):
        advice = run_plan(
            Plan(
                steps=tuple(
                    PlanStep(
                        id=f"advise_{k}",
                        agent="development",
                        task="suggest_next_steps",
                        expected_schema="development_v1",
                        context=context,
                        optional=True,  # a failed step gives the rules' recommendations
                    )
                    for k, context in enumerate(contexts, start=1)
                    if context is not None
                )
            ),
            context={},
            language=language,
            runners={"development": development_runner(llm, resources)},
            budget=budget,
            run_id=run_id,
            on_step=on_step,
            retry=retry,
        )
        plans.append(advice)
        if advice.status == "stopped":
            return stopped()

    # 6. The report.
    saved: list[MatchedPosting] = []
    report: list[ReportMatch] = []
    for k, ((p, match), found, context) in enumerate(zip(matched, gaps, contexts, strict=True), 1):
        advised_by: Literal["agent", "rules"] | None = None
        recommendations: list[dict[str, Any]] = []
        if context is not None:
            given = advice.results.get(f"advise_{k}") if advice else None
            advised_by = "agent" if given is not None else "rules"
            answer = given if given is not None else rules_recommendations(context, resources)
            recommendations = list(answer["recommendations"])  # type: ignore[arg-type]
        saved.append(MatchedPosting(posting=p, match=match, recommendations=recommendations))
        result = match.result
        assert result is not None
        report.append(
            ReportMatch(
                opportunity_id=str(p.id),
                title=p.title,
                category=str(result["category"]),
                score=match.rules.score,
                requirements_by="multi_agent" if p.read_by_agent else "rules",
                explained_by=str(result["explained_by"]),
                headline=result.get("headline"),
                rechecked=match.rechecked,
                gaps=found,
                recommendations=[FinalRecommendation.model_validate(r) for r in recommendations],
                advised_by=advised_by,
            )
        )
    report.sort(key=lambda m: (CATEGORY_ORDER.get(m.category, 9), -(m.score or 0), m.title))
    return InternshipsRun(
        outcome=combine_plans(run_id, *plans),
        report=InternshipReport(
            language=language,
            postings_considered=len(postings),
            read_by_agent=[str(i) for i in read],
            matches=report,
        ),
        read=read,
        matched=saved,
    )


def rank_postings(
    postings: Sequence[PostingCandidate],
    profile: list[ProfileSkill],
    parents: Mapping[str, set[str]],
) -> list[PostingCandidate]:
    """Strongest rules' match first, then the higher score, then the title."""

    def key(p: PostingCandidate) -> tuple[int, float, str, str]:
        rules = match_posting(profile, p.requirements, parents=parents)
        return (CATEGORY_ORDER.get(rules.category, 9), -(rules.score or 0), p.title, str(p.id))

    return sorted(postings, key=key)


def _gaps(match: AgentMatchRun, requirements: PostingRequirements) -> list[Gap]:
    """The same gap analysis `save_match` saves with the match."""
    assert match.result is not None
    final = [FinalSkill.model_validate(s) for s in match.result["skills"]]  # type: ignore[union-attr]
    raw_text = {r.skill_id: r.raw_text for r in requirements.skills}
    return analyse_gaps(final, raw_text=raw_text).gaps()


# --- the background run --------------------------------------------------------------------


def find_internships_workflow(provider_factory: Callable[[], Provider] | None = None) -> Workflow:
    """`provider_factory` gives the LLM provider for one run (default: the configured
    list); tests pass a fake one."""
    make_provider = provider_factory or (lambda: build_provider(get_settings()))
    return Workflow(
        name="find_internships",
        system="multi_agent",
        run=lambda ctx: _run(ctx, make_provider()),
    )


def _run(ctx: WorkflowContext, provider: Provider) -> PlanResult:
    with ctx.session_factory() as session:
        user = session.get(User, ctx.user_id)
        assert user is not None, "the run's user exists while it starts"
        skills = profile_for_matching(session, user)
        postings = posting_candidates(session)
        parents = skill_parents(session)
        catalogue = load_catalogue(session)

    budget = RunBudget(LIMITS)
    run = find_internships(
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
        for opportunity_id, requirements in run.read.items():
            save_requirements(session, opportunity_id, requirements, produced_by="multi_agent")
        for m in run.matched:
            assert m.match.result is not None
            save_match(
                session,
                ctx.user_id,
                m.posting.id,
                result=m.match.result,
                requirements=m.posting.requirements,
                score=m.match.rules.score,
                produced_by="multi_agent",
                language=ctx.language,
                agent_run_id=ctx.run_id,
                rechecked=[r.model_dump() for r in m.match.rechecked],
                recommendations=m.recommendations,
            )
        run_log.set_result(session, ctx.run_id, run.report.model_dump(mode="json"))
        session.commit()
    return run.outcome


def posting_candidates(session: Session, system: System = "multi_agent") -> list[PostingCandidate]:
    """Every visible posting (M13.3) with requirements, with `system`'s set if it has read
    the posting, else the rules'. Postings no system has read are left out."""
    out = []
    query = select(Opportunity).where(visible()).order_by(Opportunity.title, Opportunity.id)
    for row in session.scalars(query):
        try:
            posting = posting_for_matching(session, row.id, system)
        except NoRequirementsError:
            continue
        read = system != "rules" and bool(requirements_of(session, row.id, produced_by=system))
        out.append(
            PostingCandidate(
                id=row.id,
                title=posting.title,
                text=posting.text,
                requirements=posting.requirements,
                read_by_agent=read,
            )
        )
    return out
