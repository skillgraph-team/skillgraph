"""Keeps an evaluation run with a hosted model (Gemini) inside its free-tier limits.

    provider = QuotaWatch(real_provider, min_interval=4.5)
    budget = RunBudget(LIMITS, clock=provider.clock)    # time without the pacing waits
    ... run one profile ...
    if provider.rate_limited > before: stop, without saving that profile

Three parts:
- **Pacing** (`min_interval`, `--pace`): calls start at least that many seconds apart,
  so the agents' bursts stay under the per-minute limit. The waits are added up in
  `waited`, and `clock()` is the time without them: the run limits (B's 15 minutes) and
  the measured times use it, so pacing changes neither the results nor B against C.
- **Quota**: a limit running out is a limit of the account, not a failure of the system
  being measured. Left alone, every step after it would fail and score as missed. So
  the run (eval/run.py) stops at the first profile that hit a rate limit after the HTTP
  layer's own retries, keeps the profiles finished before it, and carries on from there
  when started again (eval/checkpoint.py). The error still reaches the caller unchanged:
  the agents see exactly what they would have seen. Only `rate_limited` is counted;
  timeouts and server errors are real failures and stay in the results.

- **Who answered**: `answered_by` counts the calls each `provider:model` answered. The
  runs use the app's fallback list (Gemini, then the local model when Gemini is over its
  limit, D-034), so the report says how much of a run each model did. The quota stop
  then only happens when every provider in the list is rate limited.

The HTTP layer's own waits after a 429 (app/llm/providers/http.py) are not taken out of
the clock; with pacing they should be rare.
"""

import time
from collections import Counter
from collections.abc import Callable, Sequence

from app.llm.errors import AllProvidersUnavailableError, ProviderUnavailableError
from app.llm.types import ChatMessage, Provider, Reply


class QuotaWatch:
    def __init__(
        self,
        provider: Provider,
        *,
        min_interval: float = 0.0,
        now: Callable[[], float] | None = None,
        sleep: Callable[[float], None] | None = None,
    ) -> None:
        self._provider = provider
        self._min_interval = min_interval
        self._now = now or (lambda: time.monotonic())  # looked up at call time (tests)
        self._sleep = sleep or (lambda seconds: time.sleep(seconds))
        self._last_start: float | None = None
        self.name = provider.name
        self.model = provider.model
        self.rate_limited = 0
        self.last_limit = ""
        """The provider's own text for the last rate limit (which limit: per minute, per day)."""
        self.waited = 0.0
        self.answered_by: Counter[str] = Counter()
        """`provider:model` -> calls it answered (with the app's fallback list: how many
        went to the local model because Gemini was over its limit, D-034)."""

    def clock(self) -> float:
        """Seconds, without the pacing waits (for RunBudget and the jobs' times)."""
        return self._now() - self.waited

    def complete(self, messages: Sequence[ChatMessage]) -> Reply:
        self._pace()
        try:
            reply = self._provider.complete(messages)
        except ProviderUnavailableError as error:
            if error.reason == "rate_limited":
                self.rate_limited += 1
                self.last_limit = str(error)
            raise
        except AllProvidersUnavailableError as error:  # the app's fallback list (D-034)
            limited = [f for f in error.failures if f.reason == "rate_limited"]
            if limited:
                self.rate_limited += 1
                self.last_limit = str(limited[0])
            raise
        self.answered_by[f"{reply.provider}:{reply.model}"] += 1
        return reply

    def _pace(self) -> None:
        if self._last_start is not None and self._min_interval > 0:
            wait = self._last_start + self._min_interval - self._now()
            if wait > 0:
                self._sleep(wait)
                self.waited += wait
        self._last_start = self._now()
