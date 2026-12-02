"""Watches for a used-up quota during an evaluation run with a hosted model (Gemini).

    provider = QuotaWatch(real_provider)
    ... run one profile ...
    if provider.rate_limited > before: stop, without saving that profile

A free-tier quota (requests per minute or per day) running out is a limit of the
account, not a failure of the system being measured. Left alone, every step after it
would fail and score as missed. So the run (eval/run.py) stops at the first profile that
hit a rate limit after the HTTP layer's own retries, keeps the profiles finished before
it, and carries on from there when started again (eval/checkpoint.py).

The error still reaches the caller unchanged: the agents see exactly what they would
have seen. Only `rate_limited` is counted; timeouts and server errors are real
failures and stay in the results.
"""

from collections.abc import Sequence

from app.llm.errors import AllProvidersUnavailableError, ProviderUnavailableError
from app.llm.types import ChatMessage, Provider, Reply


class QuotaWatch:
    def __init__(self, provider: Provider) -> None:
        self._provider = provider
        self.name = provider.name
        self.model = provider.model
        self.rate_limited = 0

    def complete(self, messages: Sequence[ChatMessage]) -> Reply:
        try:
            return self._provider.complete(messages)
        except ProviderUnavailableError as error:
            if error.reason == "rate_limited":
                self.rate_limited += 1
            raise
        except AllProvidersUnavailableError as error:  # the app's fallback list (D-034)
            if any(f.reason == "rate_limited" for f in error.failures):
                self.rate_limited += 1
            raise
