"""Matches between the logged-in user and the postings (M7.6).

POST /matches                              → 200 every match, after matching the user
                                             against every posting with the rules (System
                                             A, instant). Postings no system has read
                                             yet are skipped.
POST /matches/{opportunity_id}/agent-run   → 202 {"id": ...}: the agents (System C) match
                                             that one posting in the background, in the
                                             user's language. Follow it with GET
                                             /runs/{id}; when it succeeds, the match is
                                             saved (GET /matches/{opportunity_id}).
                                             - 404 `not_found`: no such posting
                                             - 409 `no_requirements`: no requirements yet
                                             - 409 `run_already_active`: a run is going on
GET /matches                               → 200 the user's saved matches, strongest
                                             first (category, then score).
GET /matches/{opportunity_id}              → 200 one match with each skill the posting
                                             asks for, its group and the evidence it
                                             cites. 404 `not_found` if the user has no
                                             match for it (another user's never shows).

A match: the posting (`opportunity`), `category` (strong / partial / weak), `score`,
`produced_by` (rules / multi_agent), `explained_by` (agent: show `headline`,
`explanation`, `next_step`, written in `language`; rules: show `rules_explanation`
codes), `required_matched` / `required_total`, `top_matched` / `top_gaps` (skills with
their names in en / fr / ar), `self_described_only` (the required skills it matches rest
only on what the student describes, on the CV or in the app, though code could show at least
one, D-048, D-051), `agent_run_id` (the run's
timeline), `updated_at`. The detail adds `level_fits`, `skills`, `gaps` and
`recommendations` (next steps for the gaps, saved by the "find_internships" run, M8.3;
otherwise empty). Logic: app/services/matches.py and app/services/matching_workflow.py.
"""

import uuid
from collections.abc import Callable
from typing import Annotated, cast

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.current_user import CurrentUser
from app.api.runs import StartedRun, get_background_runs
from app.db.session import DbSession
from app.db.values import Language
from app.services import matches, usage
from app.services.background_runs import BackgroundRuns, RunAlreadyActiveError, Workflow
from app.services.matching_workflow import match_opportunity_workflow
from app.services.opportunities import OpportunityNotFoundError

router = APIRouter(prefix="/matches", tags=["matches"])


MakeWorkflow = Callable[[uuid.UUID], Workflow]


def get_match_workflow() -> MakeWorkflow:
    """Makes the background run for one posting; tests replace it to use a fake LLM."""
    return match_opportunity_workflow


@router.post("")
def match_with_rules(user: CurrentUser, session: DbSession) -> list[matches.MatchSummary]:
    result = matches.match_all_with_rules(session, user)
    session.commit()
    return result


@router.post("/{opportunity_id}/agent-run", status_code=status.HTTP_202_ACCEPTED)
def match_with_agents(
    opportunity_id: uuid.UUID,
    user: CurrentUser,
    session: DbSession,
    runs: Annotated[BackgroundRuns, Depends(get_background_runs)],
    make_workflow: Annotated[MakeWorkflow, Depends(get_match_workflow)],
) -> StartedRun:
    try:
        matches.posting_for_matching(session, opportunity_id, "multi_agent")
    except OpportunityNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail={"code": "not_found"}) from None
    except matches.NoRequirementsError as error:
        raise HTTPException(status.HTTP_409_CONFLICT, detail={"code": error.code}) from None
    workflow = make_workflow(opportunity_id)
    try:
        language = cast(Language, user.preferred_language)
        run_id = runs.start(user_id=user.id, workflow=workflow, language=language)
    except RunAlreadyActiveError as error:
        raise HTTPException(status.HTTP_409_CONFLICT, detail={"code": error.code}) from None
    return StartedRun(id=run_id)


@router.get("")
def list_matches(user: CurrentUser, session: DbSession) -> list[matches.MatchSummary]:
    return matches.list_matches(session, user)


@router.get("/{opportunity_id}")
def get_match(
    opportunity_id: uuid.UUID, user: CurrentUser, session: DbSession
) -> matches.MatchDetail:
    try:
        detail = matches.get_match(session, user, opportunity_id)
    except matches.MatchNotFoundError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail={"code": error.code}) from None
    usage.count(session, "match_opened")
    session.commit()
    return detail
