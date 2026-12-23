"""The run log (M5.4): save an agent run and every message in it, and read it back as a
timeline. Agents never write; the workflow that runs a plan calls these.

    run = run_log.start_run(session, user_id=user.id, workflow="find_internships",
                            system="multi_agent", language="fr")
    result = run_plan(...)                      # app/agents/runtime/orchestrator.py
    run_log.finish_run(session, run, result)
    run_log.get_run(session, user, run.id)      # RunView, for GET /runs/{id}

A background run (M5.7, app/services/background_runs.py) also calls `record_step` after
each step, so its progress can be read while it runs; `finish_run` then saves only the
steps not saved yet. `fail_run` ends a run whose workflow crashed, and
`mark_interrupted` ends the runs a server restart cut off.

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
- A task's `context` is the same in all its copies, and can be long (a whole CV), so only
  the first copy's `envelope` holds it (T-454).

- When the user removed their GitHub data during the run (app/services/run_privacy.py), its
  row says `content_removed` as stop reason until it ends, and the messages saved from then
  on have no content.

Like the other services this flushes but never commits.

Run-level codes (in `error.code`, translated by the frontend):
- `run_crashed`: the workflow itself raised (a bug), outside any step;
- `run_interrupted` (stop_reason `interrupted`): the server stopped while it ran.
"""

import uuid
from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.agents.runtime.messages import AgentMessage
from app.agents.runtime.orchestrator import AttemptUsage, PlanResult, RunUsage, StepOutcome
from app.db.models import AgentMessage as AgentMessageRow
from app.db.models import AgentRun, User
from app.db.values import Language, System

_CLOSES_ATTEMPT = frozenset({"succeeded", "failed", "retrying"})


CONTENT_REMOVED = "content_removed"


def content_removed(session: Session, run_id: uuid.UUID) -> bool:
    """Whether the user removed GitHub data while this run was going. Locks the run's row
    until the commit: a removal either is seen here, or waits and sees what we save."""
    reason = session.scalar(
        select(AgentRun.stop_reason).where(AgentRun.id == run_id).with_for_update(key_share=True)
    )
    return reason == CONTENT_REMOVED


def without_content(envelope: dict[str, Any]) -> dict[str, Any]:
    """The same message without anything read or written by an agent. Still a valid
    envelope: a succeeded message has a `result`, an empty one."""
    out = dict(envelope)
    for key in ("context", "result"):
        if out.get(key) is not None:
            out[key] = {}
    if out.get("error") is not None:
        out["error"] = {**out["error"], "detail": None}
    return out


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
    result: dict[str, Any] | None
    """What the run produced, e.g. build_profile's changes (M6.4); None until it ends."""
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


def record_step(session: Session, run: AgentRun, outcome: StepOutcome, usage: RunUsage) -> None:
    """Progress: save one finished step's messages and the run's counters so far."""
    _set_usage(run, usage)
    _add_messages(session, run, [outcome], _saved_task_ids(session, run))
    session.flush()


def finish_run(session: Session, run: AgentRun, result: PlanResult) -> None:
    """Save how the run ended and every message copy not saved yet (see the list above)."""
    # First: it looks at the stop reason, which the next line replaces.
    _add_messages(session, run, result.steps, _saved_task_ids(session, run))
    run.status, run.stop_reason, run.error = _ending(result)
    _set_usage(run, result.usage)
    run.finished_at = datetime.now(UTC)
    session.flush()


def set_result(session: Session, run_id: uuid.UUID, result: dict[str, Any]) -> None:
    """Keep what a run produced (e.g. build_profile's changes, M6.4)."""
    run = session.get(AgentRun, run_id)
    if run is not None:
        run.result = result
        session.flush()


def fail_run(session: Session, run: AgentRun, code: str) -> None:
    """End a run that didn't produce a plan result (e.g. `run_crashed`). Steps already
    recorded stay in the log."""
    run.status = "failed"
    run.stop_reason = code
    run.error = {"code": code}
    run.finished_at = datetime.now(UTC)
    session.flush()


INTERRUPTED = "interrupted"


def mark_interrupted(session: Session) -> int:
    """At server start: every run still `running` was cut off (D-035). Mark it `failed`,
    stop reason `interrupted`. Returns how many were marked."""
    result = session.execute(
        update(AgentRun)
        .where(AgentRun.status == "running")
        .values(
            status="failed",
            stop_reason=INTERRUPTED,
            error={"code": "run_interrupted"},
            finished_at=func.now(),
        )
    )
    session.flush()
    return int(result.rowcount)  # type: ignore[attr-defined]


def has_running_run(session: Session, user_id: uuid.UUID) -> bool:
    found = session.scalar(
        select(AgentRun.id).where(AgentRun.user_id == user_id, AgentRun.status == "running")
    )
    return found is not None


def get_run(session: Session, user: User, run_id: uuid.UUID) -> RunView:
    run = session.get(AgentRun, run_id)
    if run is None or run.user_id != user.id:
        raise RunNotFoundError
    # Only what the timeline shows: the run page asks every 2 seconds, and the messages'
    # contents are long (T-454).
    m = AgentMessageRow
    rows = session.execute(
        select(
            m.sequence,
            m.task_id,
            m.sender,
            m.recipient,
            m.task,
            m.status,
            m.attempt,
            m.tokens_in,
            m.tokens_out,
            m.duration_ms,
            m.envelope["error"]["code"].astext.label("error_code"),
            m.created_at.label("at"),
        )
        .where(m.run_id == run.id)
        .order_by(m.sequence)
    ).mappings()
    return RunView(
        id=run.id,
        workflow=run.workflow,
        system=run.system,
        status=run.status,
        stop_reason=run.stop_reason if run.status != "running" else None,
        error=RunError.model_validate(run.error) if run.error else None,
        result=run.result,
        language=run.language,
        llm_calls=run.llm_calls,
        tokens_in=run.tokens_in,
        tokens_out=run.tokens_out,
        started_at=run.started_at,
        finished_at=run.finished_at,
        timeline=[TimelineEntry.model_validate(dict(row)) for row in rows],
    )


def _set_usage(run: AgentRun, usage: RunUsage) -> None:
    run.llm_calls = usage.llm_calls
    run.tokens_in = usage.tokens_in
    run.tokens_out = usage.tokens_out


def _saved_task_ids(session: Session, run: AgentRun) -> set[uuid.UUID | None]:
    return set(
        session.scalars(
            select(AgentMessageRow.task_id).where(AgentMessageRow.run_id == run.id).distinct()
        )
    )


def _add_messages(
    session: Session, run: AgentRun, outcomes: list[StepOutcome], saved: set[uuid.UUID | None]
) -> None:
    """Append the messages of the steps whose task isn't saved yet, numbered after the
    last saved row."""
    removed = content_removed(session, run.id)
    last = session.scalar(
        select(func.max(AgentMessageRow.sequence)).where(AgentMessageRow.run_id == run.id)
    )
    sequence = last or 0
    for outcome in outcomes:
        if not outcome.messages or outcome.messages[0].task_id in saved:
            continue
        usage = {u.attempt: u for u in outcome.usage}
        for i, message in enumerate(outcome.messages):
            sequence += 1
            envelope = message.model_dump(mode="json", exclude={"context"} if i else None)
            if removed:
                envelope = without_content(envelope)
            session.add(_message_row(run.id, sequence, message, envelope, usage))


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
    run_id: uuid.UUID,
    sequence: int,
    message: AgentMessage,
    envelope: dict[str, Any],
    usage: dict[int, AttemptUsage],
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
        envelope=envelope,
        tokens_in=attempt.tokens_in if attempt else 0,
        tokens_out=attempt.tokens_out if attempt else 0,
        duration_ms=attempt.duration_ms if attempt else None,
        created_at=message.updated_at,
    )
