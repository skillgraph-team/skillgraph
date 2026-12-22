"""The orchestrator (M5.3): run a plan of agent tasks in order, pass results along, retry
failures a limited number of times, and combine everything into one result.

    plan = Plan(steps=(
        PlanStep(id="opportunities", agent="opportunity", task="list_opportunities",
                 expected_schema="opportunities_v1"),
        PlanStep(id="matches", agent="matching", task="match_profile",
                 expected_schema="matches_v1", needs=("opportunities",)),
        PlanStep(id="advice", agent="development", task="suggest_next_steps",
                 expected_schema="advice_v1", needs=("matches",), optional=True),
    ))
    result = run_plan(plan, context={...}, language="fr", runners={"matching": ..., ...})
    result.status        # "succeeded", "partial" (an optional step failed) or "failed"
    result.results       # {"opportunities": {...}, "matches": {...}, ...}

How it works, step by step:
1. A `Plan` is an ordered list of `PlanStep`s. Each says which agent does which task, and
   which earlier steps' results it `needs`. The plan is checked when it's made: ids are
   unique, a step only needs steps before it, and no step goes to the orchestrator.
2. For each step, the orchestrator makes an `AgentMessage` (D-007): sender `orchestrator`,
   the step's agent, task and expected schema, the run's language, and as context the
   request context plus the step's own `context`, plus `from_steps`: the results of the
   steps it needs, by step id.
   Every message of the run has the run's id as `parent_task_id`.
3. The agent's *runner* gets the running message and returns its result as JSON. A
   runner is any function; `agent_runner()` turns an `AgentDefinition` into one that
   runs the agent loop (M5.1). Tests use fake runners.
4. If the runner raises, the error becomes a `TaskError` (`_task_error`). Retryable
   (the LLM was unavailable, or gave an invalid answer or no answer in time) and attempts
   left: the message goes to `retrying`, the orchestrator waits (1 s, then 2 s, doubling,
   at most 8 s by default; `RetryPolicy`), and tries again. Otherwise the step `failed`.
5. A required step that fails stops the run: status `failed`, later steps `not_run`.
   An optional step that fails is listed in `failed_optional`, and the run goes on with
   status `partial`. A step that needs a failed or skipped step is `skipped`, not run
   (and if it's required, the run fails).
6. Run limits (M5.4, `limits.py`): the `RunBudget` is checked before every attempt, and
   by the LLM client before every call. Once a limit is reached (`RunLimitError`), the
   step fails with the reason as its code, nothing is retried, and the run is `stopped`
   with that `stop_reason`, whether the step was optional or not.

Each attempt's LLM calls, tokens and time are kept in `StepOutcome.usage`, and the run's
totals in `PlanResult.usage`. Nothing here writes to the database: the run log service
(`app/services/run_log.py`, M5.4) saves the result, every message copy included.
"""

import logging
import time
from collections.abc import Callable, Mapping
from typing import Any, Literal, Self
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, JsonValue, model_validator

from app.agents.runtime.definition import AgentDefinition
from app.agents.runtime.errors import (
    AgentError,
    AgentInvalidAnswerError,
    AgentStepLimitError,
)
from app.agents.runtime.limits import RunBudget, RunLimitError, StopReason, Usage
from app.agents.runtime.loop import run_agent
from app.agents.runtime.messages import AgentMessage, AgentName, TaskError
from app.db.values import Language
from app.llm.client import LLMClient
from app.llm.errors import AllProvidersUnavailableError, ProviderUnavailableError

logger = logging.getLogger(__name__)

_CODE = r"^[a-z][a-z0-9_]*$"
MAX_PLAN_STEPS = 20
"""A plan longer than this is a bug: our longest real plan has about five steps."""

Runner = Callable[[AgentMessage], dict[str, JsonValue]]
"""Does one task: gets the running message, returns the result as JSON, or raises."""

StepStatus = Literal["succeeded", "failed", "skipped", "not_run"]
RunStatus = Literal["succeeded", "partial", "failed", "stopped"]

# Errors a new attempt may fix: the provider was busy, or the LLM answered badly this
# time. The token limit, or a bug of ours, would just happen again.
_RETRYABLE: tuple[type[Exception], ...] = (
    ProviderUnavailableError,
    AllProvidersUnavailableError,
    AgentInvalidAnswerError,
    AgentStepLimitError,
)


class PlanStep(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    id: str = Field(pattern=_CODE, max_length=64)
    agent: AgentName
    task: str = Field(pattern=_CODE, max_length=100)
    expected_schema: str = Field(pattern=_CODE, max_length=100)
    needs: tuple[str, ...] = ()
    """Ids of earlier steps whose results this step gets in `context["from_steps"]`."""
    optional: bool = False
    """If it fails, the run goes on (status `partial`) instead of stopping."""
    context: dict[str, JsonValue] = {}
    """This step's own context, added to the request context (e.g. the one source a
    Profile Agent step reads, M6.4). Its keys win over the request's."""


class Plan(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    steps: tuple[PlanStep, ...] = Field(min_length=1, max_length=MAX_PLAN_STEPS)

    @model_validator(mode="after")
    def _check(self) -> Self:
        seen: set[str] = set()
        for s in self.steps:
            if s.agent == "orchestrator":
                raise ValueError(f"step {s.id}: the orchestrator can't send a task to itself")
            if s.id in seen:
                raise ValueError(f"step ids must be unique: {s.id}")
            later = [n for n in s.needs if n not in seen]
            if later:
                raise ValueError(f"step {s.id} may only need earlier steps, not {later}")
            seen.add(s.id)
        return self


class RetryPolicy(BaseModel):
    """Attempts per step, and the wait before each new attempt:
    `first_wait * factor ** (n - 1)` seconds before retry n, at most `max_wait`."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    max_attempts: int = Field(default=3, ge=1, le=10)
    first_wait: float = Field(default=1.0, ge=0)
    factor: float = Field(default=2.0, ge=1)
    max_wait: float = Field(default=8.0, ge=0)

    def wait_before(self, retry_number: int) -> float:
        return min(self.first_wait * self.factor ** (retry_number - 1), self.max_wait)


class AttemptUsage(BaseModel):
    """What one attempt used. LLM calls and tokens are counted by the run's budget."""

    attempt: int
    llm_calls: int
    tokens_in: int
    tokens_out: int
    duration_ms: int


class RunUsage(BaseModel):
    llm_calls: int = 0
    tokens_in: int = 0
    tokens_out: int = 0
    seconds: float = 0.0


class StepOutcome(BaseModel):
    step_id: str
    agent: AgentName
    optional: bool
    status: StepStatus
    attempts: int = 0
    result: dict[str, JsonValue] | None = None
    error: TaskError | None = None
    skipped_because: list[str] = []
    """For `skipped`: the steps it needed that failed or were skipped."""
    messages: list[AgentMessage] = []
    """Every copy of the step's message, in order (for the run log, M5.4)."""
    usage: list[AttemptUsage] = []
    """One entry per attempt, in order."""


StepCallback = Callable[[StepOutcome, RunUsage], None]
"""Called after each step: its outcome, and what the run has used so far."""


class PlanResult(BaseModel):
    run_id: UUID
    status: RunStatus
    steps: list[StepOutcome]
    results: dict[str, dict[str, JsonValue]]
    """The result of every step that succeeded, by step id."""
    failed_step: str | None = None
    """The step that ended the run: a required step that failed (status `failed`), or
    the step that reached a run limit (status `stopped`)."""
    stop_reason: StopReason | None = None
    """For `stopped`: which run limit was reached."""
    failed_optional: list[str] = []
    """Optional steps that failed or were skipped, in plan order."""
    usage: RunUsage = RunUsage()


def run_plan(
    plan: Plan,
    *,
    context: Mapping[str, JsonValue],
    language: Language,
    runners: Mapping[AgentName, Runner],
    retry: RetryPolicy | None = None,
    sleep: Callable[[float], None] = time.sleep,
    budget: RunBudget | None = None,
    run_id: UUID | None = None,
    on_step: StepCallback | None = None,
) -> PlanResult:
    """Run `plan`. Without a `budget`, the default limits apply. Calls and tokens are only
    counted if the runners' LLM client comes from `budget.client()`.

    `run_id` (default: a new id) is every message's `parent_task_id`; pass the
    `agent_runs` id to tie them to the saved run. `on_step` is called after each step
    with its outcome and the run's usage so far, so a background run can save its
    progress (M5.7). An error it raises stops the run (it isn't caught here)."""
    missing = sorted({s.agent for s in plan.steps} - set(runners))
    if missing:
        raise ValueError(f"no runner for: {', '.join(missing)}")
    policy = retry or RetryPolicy()
    budget = budget or RunBudget()
    run_id = run_id or uuid4()
    results: dict[str, dict[str, JsonValue]] = {}
    unusable: set[str] = set()  # steps that failed or were skipped
    outcomes: list[StepOutcome] = []
    failed_step: str | None = None
    stop_reason: StopReason | None = None

    for s in plan.steps:
        if failed_step is not None:
            outcomes.append(_outcome(s, "not_run"))
            continue
        blocked = [n for n in s.needs if n in unusable]
        if blocked:
            outcome = _outcome(s, "skipped", skipped_because=blocked)
        else:
            message = AgentMessage(
                parent_task_id=run_id,
                sender="orchestrator",
                recipient=s.agent,
                task=s.task,
                expected_schema=s.expected_schema,
                context=_context(context, s, results),
                language=language,
            )
            outcome, stop_reason = _run_step(s, message, runners[s.agent], policy, sleep, budget)
        outcomes.append(outcome)
        if on_step is not None:
            on_step(outcome, _run_usage(budget))
        if outcome.status == "succeeded" and outcome.result is not None:
            results[s.id] = outcome.result
        else:
            unusable.add(s.id)
            if not s.optional or stop_reason is not None:
                failed_step = s.id

    failed_optional = [o.step_id for o in outcomes if o.optional and o.step_id in unusable]
    status: RunStatus = "succeeded"
    if stop_reason is not None:
        status = "stopped"
    elif failed_step is not None:
        status = "failed"
    elif failed_optional:
        status = "partial"
    return PlanResult(
        run_id=run_id,
        status=status,
        steps=outcomes,
        results=results,
        failed_step=failed_step,
        stop_reason=stop_reason,
        failed_optional=failed_optional,
        usage=_run_usage(budget),
    )


def combine_plans(run_id: UUID, *results: PlanResult | None) -> PlanResult:
    """Plans run one after the other with one budget, as one result for the run log:
    steps in order, the worst ending. Plans not run (None) are left out."""
    done = [r for r in results if r is not None]
    if not done:
        return PlanResult(run_id=run_id, status="succeeded", steps=[], results={})
    order: dict[str, int] = {"succeeded": 0, "partial": 1, "failed": 2, "stopped": 3}
    worst = max(done, key=lambda r: order[r.status])
    return PlanResult(
        run_id=run_id,
        status=worst.status,
        steps=[s for r in done for s in r.steps],
        results={k: v for r in done for k, v in r.results.items()},
        failed_step=worst.failed_step,
        stop_reason=worst.stop_reason,
        failed_optional=[s for r in done for s in r.failed_optional],
        usage=done[-1].usage,  # the budget is shared, so the last plan's usage is the total
    )


def _run_usage(budget: RunBudget) -> RunUsage:
    used = budget.used
    return RunUsage(
        llm_calls=used.llm_calls,
        tokens_in=used.tokens_in,
        tokens_out=used.tokens_out,
        seconds=budget.elapsed(),
    )


def agent_runner(definition: AgentDefinition[Any], llm: LLMClient) -> Runner:
    """A runner that does the task with the agent loop (M5.1) and returns its answer."""

    def run(message: AgentMessage) -> dict[str, JsonValue]:
        result = run_agent(
            definition,
            task=message.task,
            context=message.context,
            language=message.language,
            llm=llm,
        )
        answer: dict[str, JsonValue] = result.answer.model_dump(mode="json")
        return answer

    return run


def _run_step(
    s: PlanStep,
    message: AgentMessage,
    runner: Runner,
    policy: RetryPolicy,
    sleep: Callable[[float], None],
    budget: RunBudget,
) -> tuple[StepOutcome, StopReason | None]:
    """Run one step with retries. Also returns the stop reason if a run limit was hit."""
    history = [message]
    usage: list[AttemptUsage] = []
    while True:
        message = message.start()
        history.append(message)
        used_before, started = budget.used, budget.clock()
        try:
            budget.check()
            result = runner(message)
        except Exception as err:  # noqa: BLE001 - every failure is recorded, see _task_error
            usage.append(_attempt_usage(message.attempt, budget, used_before, started))
            error = _task_error(s, err)
            if error.retryable and message.attempt < policy.max_attempts:
                message = message.retry(error)
                history.append(message)
                # Never wait past the run's time limit: the next check then stops the run.
                left = max(0.0, budget.ends_at() - budget.clock())
                sleep(min(policy.wait_before(message.attempt), left))
                continue
            message = message.fail(error)
            history.append(message)
            outcome = _outcome(
                s, "failed", attempts=message.attempt, error=error, messages=history, usage=usage
            )
            return outcome, err.reason if isinstance(err, RunLimitError) else None
        usage.append(_attempt_usage(message.attempt, budget, used_before, started))
        message = message.succeed(result)
        history.append(message)
        outcome = _outcome(
            s, "succeeded", attempts=message.attempt, result=result, messages=history, usage=usage
        )
        return outcome, None


def _attempt_usage(
    attempt: int, budget: RunBudget, used_before: Usage, started: float
) -> AttemptUsage:
    delta = budget.used - used_before
    return AttemptUsage(
        attempt=attempt,
        llm_calls=delta.llm_calls,
        tokens_in=delta.tokens_in,
        tokens_out=delta.tokens_out,
        duration_ms=round((budget.clock() - started) * 1000),
    )


def _task_error(s: PlanStep, err: Exception) -> TaskError:
    """The envelope's error for an exception. Agent and LLM errors keep their code. Any
    other exception is a bug: it's logged with its traceback and recorded as `step_crashed`
    instead of crashing the whole run (an optional step must not take the run down)."""
    if isinstance(err, RunLimitError):
        return TaskError(code=err.code, detail=str(err), retryable=False)
    retryable = isinstance(err, _RETRYABLE)
    if isinstance(err, AgentError | ProviderUnavailableError | AllProvidersUnavailableError):
        return TaskError(code=err.code, detail=str(err)[:2000], retryable=retryable)
    logger.exception("step %s (agent %s) crashed", s.id, s.agent)
    return TaskError(code="step_crashed", detail=f"{type(err).__name__}: {err}"[:2000])


def _context(
    request: Mapping[str, JsonValue], s: PlanStep, results: Mapping[str, dict[str, JsonValue]]
) -> dict[str, JsonValue]:
    context = dict(request) | s.context
    if s.needs:
        context["from_steps"] = {n: results[n] for n in s.needs}
    return context


def _outcome(s: PlanStep, status: StepStatus, **fields: Any) -> StepOutcome:
    return StepOutcome(step_id=s.id, agent=s.agent, optional=s.optional, status=status, **fields)
