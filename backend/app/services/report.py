"""The user's report (M8.4): the latest "Find internships" run (M8.3) and what it found,
ready for the report page and the dashboard.

    view = latest_report(session, user)   # raises ReportNotFoundError if never run
    view.run      # how far the run got: status, `agents_reached`, times
    view.report   # None while it runs, or if it failed or stopped; else the report

How it works:
1. The latest run of the workflow `find_internships` for this user, by start time.
2. `agents_reached`: the agents the run has sent a task to so far, in order (from the
   run log), so the page can show which part of the workflow it's in.
3. The report is the run's result (`InternshipReport`) with, added for the screen:
   each skill's names in en / fr / ar (gaps, next steps), and each posting's
   details (organization, location, link), and each next step's self-test, when the
   skill has one the user can take and hasn't passed (M11.10), and whether each match
   rests only on what the student describes (`self_described_only`, M18.5), from the saved match
   and today's evidence. A posting deleted since the run is left out.
   Sentences stay as the agents wrote them, in the run's language.

Read-only: nothing here changes the database.
"""

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.development import ChosenResource
from app.db.models import AgentMessage as AgentMessageRow
from app.db.models import AgentRun, Match, Opportunity, User
from app.opportunities.visibility import visible
from app.services.assessments import recommendable_self_tests
from app.services.find_internships_workflow import InternshipReport
from app.services.match_basis import match_basis
from app.services.matches import SkillName, skill_names
from app.services.opportunities import OpportunitySummary
from app.services.run_log import RunError

WORKFLOW = "find_internships"


class ReportNotFoundError(Exception):
    """The user has never started "Find internships"."""

    code = "not_found"


class ReportRun(BaseModel):
    id: uuid.UUID
    status: str
    """running / succeeded / failed / stopped."""
    stop_reason: str | None
    error: RunError | None
    language: str
    started_at: datetime
    finished_at: datetime | None
    agents_reached: list[str]
    """Agents sent a task so far, in order (e.g. opportunity, evidence, matching)."""


class ReportGap(SkillName):
    priority: int
    importance: str
    kind: str
    """`missing` or `weak` (shown as "to strengthen")."""
    raw_text: str
    """The posting's words asking for it, as written."""


class ReportRecommendation(SkillName):
    priority: int
    importance: str
    kind: str
    project_idea: str | None
    how_to_show: str | None
    """Both None when written by the rules: show the resources only."""
    resources: list[ChosenResource]
    written_by: str
    self_test_id: uuid.UUID | None = None
    """The skill's self-test, when one can start and the user hasn't passed it (M11.10,
    D-040). Added when the report is read, never written by an agent."""


class ReportMatch(BaseModel):
    opportunity: OpportunitySummary
    category: str
    requirements_by: str
    explained_by: str
    headline: str | None
    gaps: list[ReportGap]
    recommendations: list[ReportRecommendation]
    advised_by: str | None
    self_described_only: bool
    """As on the match itself (`MatchSummary.self_described_only`); false if it isn't
    saved any more."""


class ReportBody(BaseModel):
    language: str
    postings_considered: int
    read_by_agent: int
    """How many postings the Opportunity Agent read during this run."""
    matches: list[ReportMatch]
    """Strongest first."""


class ReportView(BaseModel):
    run: ReportRun
    report: ReportBody | None


def latest_report(session: Session, user: User) -> ReportView:
    run = session.scalars(
        select(AgentRun)
        .where(AgentRun.user_id == user.id, AgentRun.workflow == WORKFLOW)
        .order_by(AgentRun.started_at.desc(), AgentRun.id.desc())
        .limit(1)
    ).first()
    if run is None:
        raise ReportNotFoundError
    report = None
    if run.status == "succeeded" and run.result:
        report = _body(
            session,
            user,
            InternshipReport.model_validate(run.result),
            recommendable_self_tests(session, user),
        )
    return ReportView(
        run=ReportRun(
            id=run.id,
            status=run.status,
            stop_reason=run.stop_reason,
            error=RunError.model_validate(run.error) if run.error else None,
            language=run.language,
            started_at=run.started_at,
            finished_at=run.finished_at,
            agents_reached=_agents_reached(session, run.id),
        ),
        report=report,
    )


def _agents_reached(session: Session, run_id: uuid.UUID) -> list[str]:
    recipients = session.scalars(
        select(AgentMessageRow.recipient)
        .where(AgentMessageRow.run_id == run_id)
        .order_by(AgentMessageRow.sequence)
    )
    out: list[str] = []
    for r in recipients:
        if r != "orchestrator" and r not in out:
            out.append(r)
    return out


def _body(
    session: Session, user: User, report: InternshipReport, self_tests: dict[str, uuid.UUID]
) -> ReportBody:
    names = skill_names(session)
    ids = [uuid.UUID(m.opportunity_id) for m in report.matches]
    postings = {
        o.id: o
        for o in session.scalars(select(Opportunity).where(Opportunity.id.in_(ids), visible()))
    }
    basis = match_basis(session, user)
    described_only = {
        match.opportunity_id
        for match in session.scalars(
            select(Match).where(Match.user_id == user.id, Match.opportunity_id.in_(ids))
        )
        if basis.self_described_only(match)
    }

    def named(skill_id: str, **fields: Any) -> dict[str, Any]:
        return {"skill_id": skill_id, "names": names.get(skill_id, _same(skill_id)), **fields}

    matches = []
    for m in report.matches:
        posting = postings.get(uuid.UUID(m.opportunity_id))
        if posting is None:  # deleted or hidden since the run (withdrawn, closed: M13.3)
            continue
        matches.append(
            ReportMatch(
                opportunity=OpportunitySummary.model_validate(posting),
                category=m.category,
                requirements_by=m.requirements_by,
                explained_by=m.explained_by,
                headline=m.headline,
                gaps=[
                    ReportGap(
                        **named(g.skill_id),
                        priority=g.priority,
                        importance=g.importance,
                        kind=g.kind,
                        raw_text=g.raw_text,
                    )
                    for g in m.gaps
                ],
                recommendations=[
                    ReportRecommendation(
                        **named(r.skill_id),
                        priority=r.priority,
                        importance=r.importance,
                        kind=r.kind,
                        project_idea=r.project_idea,
                        how_to_show=r.how_to_show,
                        resources=r.resources,
                        written_by=r.written_by,
                        self_test_id=self_tests.get(r.skill_id),
                    )
                    for r in m.recommendations
                ],
                advised_by=m.advised_by,
                self_described_only=posting.id in described_only,
            )
        )
    return ReportBody(
        language=report.language,
        postings_considered=report.postings_considered,
        read_by_agent=len(report.read_by_agent),
        matches=matches,
    )


def _same(skill_id: str) -> dict[str, str]:
    return {"en": skill_id, "fr": skill_id, "ar": skill_id}
