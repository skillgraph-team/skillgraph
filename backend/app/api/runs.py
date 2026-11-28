"""Agent runs (M5.4).

GET /runs/{id}  → 200 the run and its timeline. Only the caller's own runs: any other id
                  (another user's, an evaluation run, or none) answers 404 `not_found`.

The run: `id`, `workflow`, `system`, `status` (running / succeeded / failed / stopped),
`stop_reason` (`step_failed`, or the limit reached: `max_llm_calls`, `max_tokens`,
`max_time`), `error` (`code`, plus the `step` that ended the run or the optional `steps`
that failed), `language`, `llm_calls`, `tokens_in`, `tokens_out`, `started_at`,
`finished_at`. The `timeline`: every message copy in order, with `sequence`, `task_id`,
`sender`, `recipient`, `task`, `status`, `attempt`, `tokens_in`, `tokens_out`,
`duration_ms`, `error_code` and `at`. Message contents (context, results) aren't sent:
they can quote the CV, and the timeline doesn't need them.

How runs are saved: app/services/run_log.py.
"""

import uuid

from fastapi import APIRouter, HTTPException, status

from app.api.current_user import CurrentUser
from app.db.session import DbSession
from app.services import run_log
from app.services.run_log import RunView

router = APIRouter(prefix="/runs", tags=["runs"])


@router.get("/{run_id}")
def get_run(run_id: uuid.UUID, user: CurrentUser, session: DbSession) -> RunView:
    try:
        return run_log.get_run(session, user, run_id)
    except run_log.RunNotFoundError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail={"code": error.code}) from None
