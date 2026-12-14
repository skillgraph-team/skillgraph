"""Hard limits for a whole run (M5.4): LLM calls, tokens and time, shared by every agent
in the run. One stuck run must not use up a free model's quota.

    budget = RunBudget(RunLimits(max_llm_calls=30))
    llm = budget.client(provider)            # every call through it is counted and checked
    run_plan(..., runners={"matching": agent_runner(definition, llm)}, budget=budget)

How it works:
- `LimitedProvider` wraps the real provider (usually the Gemini-then-Ollama list). Before
  each call it asks the budget `check()`; then it counts the call, and after the answer
  the tokens. A call that fails (rate limit, timeout) still counts: it used quota.
- `check()` raises `RunLimitError` with the reason (`max_llm_calls`, `max_tokens`,
  `max_time`) once a limit is reached. The orchestrator also checks before every attempt,
  so the time limit holds even for steps that make no LLM call.
- Calls and tokens are checked *between* calls: the last call can take the token count
  past the limit. Time also holds *inside* a call (decided 2026-12-14): the call runs
  under the run's deadline (app/llm/deadline.py), so retries, waits and HTTP timeouts
  stop when the time is up instead of running on (a dry run took 15 min of a 5 min budget).

These are per run; the agent loop's `max_steps` / `max_tokens` (M5.1) are per agent.
"""

import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.llm import deadline
from app.llm.client import LLMClient
from app.llm.types import ChatMessage, Provider, Reply

StopReason = Literal["max_llm_calls", "max_tokens", "max_time"]


class RunLimits(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    max_llm_calls: int = Field(default=30, ge=1)
    """Requests to the LLM, repairs included (a fallback to Ollama counts as one)."""
    max_tokens: int = Field(default=200_000, ge=1)
    """Prompt + answer tokens over the whole run."""
    max_seconds: float = Field(default=300.0, gt=0)
    """Wall-clock time since the run started, waits between retries included."""


class RunLimitError(Exception):
    """A run limit was reached. The run stops; nothing is retried."""

    def __init__(self, reason: StopReason, detail: str) -> None:
        super().__init__(f"run stopped ({reason}): {detail}")
        self.reason = reason
        self.code: str = reason


@dataclass(frozen=True)
class Usage:
    llm_calls: int = 0
    tokens_in: int = 0
    tokens_out: int = 0

    def __sub__(self, other: "Usage") -> "Usage":
        return Usage(
            self.llm_calls - other.llm_calls,
            self.tokens_in - other.tokens_in,
            self.tokens_out - other.tokens_out,
        )


class RunBudget:
    """What one run has used so far, and its limits. Not thread-safe: one run, one budget."""

    def __init__(
        self, limits: RunLimits | None = None, *, clock: Callable[[], float] = time.monotonic
    ) -> None:
        self.limits = limits or RunLimits()
        self.clock = clock
        self._start = clock()
        self._used = Usage()

    @property
    def used(self) -> Usage:
        return self._used

    def elapsed(self) -> float:
        return self.clock() - self._start

    def ends_at(self) -> float:
        """When the time limit is reached, on `clock`."""
        return self._start + self.limits.max_seconds

    def check(self) -> None:
        """Raise `RunLimitError` if any limit is reached."""
        used, limits = self._used, self.limits
        if used.llm_calls >= limits.max_llm_calls:
            raise RunLimitError("max_llm_calls", f"{used.llm_calls} of {limits.max_llm_calls}")
        tokens = used.tokens_in + used.tokens_out
        if tokens >= limits.max_tokens:
            raise RunLimitError("max_tokens", f"{tokens} of {limits.max_tokens}")
        if self.elapsed() >= limits.max_seconds:
            raise RunLimitError("max_time", f"{self.elapsed():.1f} s of {limits.max_seconds} s")

    def count_call(self) -> None:
        self._used = Usage(self._used.llm_calls + 1, self._used.tokens_in, self._used.tokens_out)

    def count_tokens(self, reply: Reply) -> None:
        self._used = Usage(
            self._used.llm_calls,
            self._used.tokens_in + (reply.prompt_tokens or 0),
            self._used.tokens_out + (reply.completion_tokens or 0),
        )

    def client(self, provider: Provider) -> LLMClient:
        """An LLM client whose every call is checked and counted against this budget."""
        return LLMClient(LimitedProvider(provider, self), clock=self.clock)


class LimitedProvider:
    def __init__(self, provider: Provider, budget: RunBudget) -> None:
        self._provider = provider
        self._budget = budget
        self.name = provider.name
        self.model = provider.model

    def complete(self, messages: Sequence[ChatMessage]) -> Reply:
        self._budget.check()
        self._budget.count_call()
        with deadline.until(self._budget.ends_at(), self._budget.clock):
            reply = self._provider.complete(messages)
        self._budget.count_tokens(reply)
        return reply
