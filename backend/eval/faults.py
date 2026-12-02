"""A provider that fails a fixed share of LLM calls, for the failure-recovery experiment
(M9.3, GLOSSARY: fault injection).

    provider = FaultyProvider(real_provider, rate=0.3, seed=1)

Each call, a seeded random draw decides whether it fails (probability `rate`). A failing
call fails in one of the two ways free models fail most (M5.5), half of the time each:
- **unavailable**: `ProviderUnavailableError` (a timeout), before the model is asked; the
  orchestrator retries the step (3 attempts, RetryPolicy);
- **invalid**: the model is not asked and the reply is text that isn't JSON; the LLM
  client asks once for a repair, and if that fails too, the step is retried.
Failed calls still count against the run's limits (the budget wraps this provider), as
real ones would. The same seed fails the same calls, so a run can be repeated.
`calls` and `injected` count every call and every injected failure.
"""

import random
from collections.abc import Sequence

from app.llm.errors import ProviderUnavailableError
from app.llm.types import ChatMessage, Provider, Reply

NOT_JSON = "Sorry, I can't answer that right now."


class FaultyProvider:
    def __init__(self, provider: Provider, *, rate: float, seed: int = 0) -> None:
        if not 0.0 <= rate <= 1.0:
            raise ValueError("rate is a share of calls, from 0 to 1")
        self._provider = provider
        self._random = random.Random(seed)
        self.rate = rate
        self.name = provider.name
        self.model = provider.model
        self.calls = 0
        self.injected = 0

    def complete(self, messages: Sequence[ChatMessage]) -> Reply:
        self.calls += 1
        fails = self._random.random() < self.rate
        unavailable = self._random.random() < 0.5  # drawn every call, so seeds stay aligned
        if not fails:
            return self._provider.complete(messages)
        self.injected += 1
        if unavailable:
            raise ProviderUnavailableError(self.name, "timeout")
        return Reply(provider=self.name, model=self.model, text=NOT_JSON, source="live")
