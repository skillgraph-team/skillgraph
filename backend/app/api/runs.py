"""Agent runs (M5.4, M5.7).

POST /runs      {"workflow": "<name>"} → 202 {"id": ...}: starts the workflow in the
                  background, in the user's preferred language. Follow it with GET.
                  Workflows: `build_profile` (M6.4), `find_internships` (M8.3, its
                  `result` is the combined report).
                  - 404 `unknown_workflow`: no such workflow (app/services/workflows.py)
                  - 409 `run_already_active`: the user already has a run in progress
                  - 403 `plan_limit_reached`: the week's AI runs are used up (M16.1)
GET /runs/{id}  → 200 the run and its timeline (while it runs: the steps done so far).
                  Only the caller's own runs: any other id (another user's, an
                  evaluation run, or none) answers 404 `not_found`.

The run: `id`, `workflow`, `system`, `status` (running / succeeded / failed / stopped),
`stop_reason` (`step_failed`, or the limit reached: `max_llm_calls`, `max_tokens`,
`max_time`), `error` (`code`, plus the `step` that ended the run or the optional `steps`
that failed), `language`, `llm_calls`, `tokens_in`, `tokens_out`, `started_at`,
`finished_at`. The `timeline`: every message copy in order, with `sequence`, `task_id`,
`sender`, `recipient`, `task`, `status`, `attempt`, `tokens_in`, `tokens_out`,
`duration_ms`, `error_code` and `at`. Message contents (context, results) aren't sent:
they can quote the CV, and the timeline doesn't need them.

How runs are saved: app/services/run_log.py. How they run: app/services/background_runs.py.
"""

import uuid
from concurrent.futures import ThreadPoolExecutor
from functools import cache
from typing import Annotated, cast

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field

from app.api.current_user import CurrentUser
from app.db.session import DbSession, SessionLocal
from app.db.values import Language
from app.services import plans, run_log
from app.services.background_runs import BackgroundRuns, RunAlreadyActiveError
from app.services.run_log import RunView
from app.services.workflows import WORKFLOWS

router = APIRouter(prefix="/runs", tags=["runs"])

RUN_THREADS = 4
"""Runs at the same time across all users (one per user at most). Waiting on the LLM
leaves the CPU free, so a few threads are plenty for the demo (D-035)."""


@cache
def get_background_runs() -> BackgroundRuns:
    """One shared runner for the whole process. Tests replace this dependency."""
    return BackgroundRuns(SessionLocal, ThreadPoolExecutor(max_workers=RUN_THREADS))


class StartRunIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    workflow: str = Field(pattern=r"^[a-z][a-z0-9_]*$", max_length=50)


class StartedRun(BaseModel):
    id: uuid.UUID


@router.post("", status_code=status.HTTP_202_ACCEPTED)
def start_run(
    body: StartRunIn,
    user: CurrentUser,
    session: DbSession,
    runs: Annotated[BackgroundRuns, Depends(get_background_runs)],
) -> StartedRun:
    workflow = WORKFLOWS.get(body.workflow)
    if workflow is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail={"code": "unknown_workflow"})
    plans.check_user(session, user, "agent_runs_per_week")
    try:
        # The database's CHECK keeps preferred_language to en / fr / ar.
        language = cast(Language, user.preferred_language)
        run_id = runs.start(user_id=user.id, workflow=workflow, language=language)
    except RunAlreadyActiveError as error:
        raise HTTPException(status.HTTP_409_CONFLICT, detail={"code": error.code}) from None
    return StartedRun(id=run_id)


@router.get("/{run_id}")
def get_run(run_id: uuid.UUID, user: CurrentUser, session: DbSession) -> RunView:
    try:
        return run_log.get_run(session, user, run_id)
    except run_log.RunNotFoundError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail={"code": error.code}) from None
