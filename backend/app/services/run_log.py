"""The run log (M5.4): save an agent run and every message in it, and read it back as a
timeline. Agents never write; the workflow that runs a plan calls these.

    run = run_log.start_run(session, user_id=user.id, workflow="find_internships",
                            system="multi_agent", language="fr")
    result = run_plan(...)                      # app/agents/runtime/orchestrator.py
    run_log.finish_run(session, run, result)
    run_log.get_run(session, user, run.id)      # RunView, for GET /runs/{id}

How a `PlanResult` is saved:
- The `agent_runs` row gets the status, the totals (LLM calls, tokens), `finished_at`,
  and why it ended:
    - succeeded: status `succeeded`.
    - partial: status `succeeded`, error `optional_steps_failed` with the failed `steps`.
    - failed: status `failed`, stop_reason `step_failed`, error = the step's error code
      and the `step`.
    - stopped: status `stopped`, stop_reason and error code = the limit reached
      (`max_llm_calls`, `max_tokens`, `max_time`), and the `step` that reached it.
- Every copy of every message becomes one `agent_messages` row, numbered in order
  (`sequence` 1, 2, ...). The copy that closes an attempt (`succeeded`, `failed`,
  `retrying`) carries that attempt's tokens and duration; the others have 0 tokens and no
  duration. `created_at` is when the copy was made, so the timeline shows real times.

Like the other services this flushes but never commits.
"""

import uuid
from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.runtime.messages import AgentMessage
from app.agents.runtime.orchestrator import AttemptUsage, PlanResult
from app.db.models import AgentMessage as AgentMessageRow
from app.db.models import AgentRun, User
from app.db.values import Language, System

_CLOSES_ATTEMPT = frozenset({"succeeded", "failed", "retrying"})


class RunNotFoundError(Exception):
    """No run with that id belongs to this user."""

    code = "not_found"


class TimelineEntry(BaseModel):
    sequence: int
    task_id: uuid.UUID | None
    sender: str
    recipient: str
    task: str
    status: str | None
    attempt: int
    tokens_in: int
    tokens_out: int
    duration_ms: int | None
    error_code: str | None
    at: datetime


class RunError(BaseModel):
    code: str
    step: str | None = None
    steps: list[str] = []


class RunView(BaseModel):
    id: uuid.UUID
    workflow: str
    system: str
    status: str
    stop_reason: str | None
    error: RunError | None
    language: str
    llm_calls: int
    tokens_in: int
    tokens_out: int
    started_at: datetime
    finished_at: datetime | None
    timeline: list[TimelineEntry]


def start_run(
    session: Session,
    *,
    user_id: uuid.UUID | None,
    workflow: str,
    system: System,
    language: Language,
) -> AgentRun:
    """A new `running` run. `user_id` is None for evaluation runs."""
    run = AgentRun(
        user_id=user_id,
        workflow=workflow,
        system=system,
        status="running",
        language=language,
        llm_calls=0,
        tokens_in=0,
        tokens_out=0,
    )
    session.add(run)
    session.flush()
    return run


def finish_run(session: Session, run: AgentRun, result: PlanResult) -> None:
    """Save how the run ended and every message copy (see the list above)."""
    run.status, run.stop_reason, run.error = _ending(result)
    run.llm_calls = result.usage.llm_calls
    run.tokens_in = result.usage.tokens_in
    run.tokens_out = result.usage.tokens_out
    run.finished_at = datetime.now(UTC)

    sequence = 0
    for outcome in result.steps:
        usage = {u.attempt: u for u in outcome.usage}
        for message in outcome.messages:
            sequence += 1
            session.add(_message_row(run.id, sequence, message, usage))
    session.flush()


def get_run(session: Session, user: User, run_id: uuid.UUID) -> RunView:
    run = session.get(AgentRun, run_id)
    if run is None or run.user_id != user.id:
        raise RunNotFoundError
    rows = session.scalars(
        select(AgentMessageRow)
        .where(AgentMessageRow.run_id == run.id)
        .order_by(AgentMessageRow.sequence)
    )
    return RunView(
        id=run.id,
        workflow=run.workflow,
        system=run.system,
        status=run.status,
        stop_reason=run.stop_reason,
        error=RunError.model_validate(run.error) if run.error else None,
        language=run.language,
        llm_calls=run.llm_calls,
        tokens_in=run.tokens_in,
        tokens_out=run.tokens_out,
        started_at=run.started_at,
        finished_at=run.finished_at,
        timeline=[_entry(row) for row in rows],
    )


def _ending(result: PlanResult) -> tuple[str, str | None, dict[str, Any] | None]:
    if result.status == "succeeded":
        return "succeeded", None, None
    if result.status == "partial":
        return "succeeded", None, {"code": "optional_steps_failed", "steps": result.failed_optional}
    step = next(o for o in result.steps if o.step_id == result.failed_step)
    code = step.error.code if step.error else "step_failed"
    error = {"code": code, "step": step.step_id}
    if result.status == "stopped":
        return "stopped", result.stop_reason, error
    return "failed", "step_failed", error


def _message_row(
    run_id: uuid.UUID, sequence: int, message: AgentMessage, usage: dict[int, AttemptUsage]
) -> AgentMessageRow:
    attempt = usage.get(message.attempt) if message.status in _CLOSES_ATTEMPT else None
    return AgentMessageRow(
        run_id=run_id,
        sequence=sequence,
        task_id=message.task_id,
        parent_task_id=message.parent_task_id,
        sender=message.sender,
        recipient=message.recipient,
        task=message.task,
        status=message.status,
        attempt=message.attempt,
        envelope=message.model_dump(mode="json"),
        tokens_in=attempt.tokens_in if attempt else 0,
        tokens_out=attempt.tokens_out if attempt else 0,
        duration_ms=attempt.duration_ms if attempt else None,
        created_at=message.updated_at,
    )


def _entry(row: AgentMessageRow) -> TimelineEntry:
    error = row.envelope.get("error")
    return TimelineEntry(
        sequence=row.sequence,
        task_id=row.task_id,
        sender=row.sender,
        recipient=row.recipient,
        task=row.task,
        status=row.status,
        attempt=row.attempt,
        tokens_in=row.tokens_in,
        tokens_out=row.tokens_out,
        duration_ms=row.duration_ms,
        error_code=error["code"] if isinstance(error, dict) else None,
        at=row.created_at,
    )
