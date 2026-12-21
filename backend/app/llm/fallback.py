"""The fallback list (D-034): ask the providers in order, and move to the next one only
when the current one can't answer right now (`ProviderUnavailableError`: quota, rate
limit, busy, timeout, no connection).

A bad answer, or a setup mistake like a wrong key, never falls back: the first is the
client's job (one repair attempt), the second must be fixed, not hidden.
The `Reply` says which provider and model actually answered.

A provider that asked us to wait (`retry_after`: a used-up daily quota asks for hours)
is skipped until then, so later requests go straight to the next provider instead of
waiting on retries that can't work. One that gave no wait is asked again next time.
When **every** provider is resting and the shortest rest ends within `SHORT_WAIT_SECONDS`
(a per-minute limit), the call waits for it instead of failing: with Gemini alone (the
cloud, D-008) a per-minute limit must not fail a whole run. A long rest (a used-up daily
quota asks for hours) still fails at once, and so does any wait longer than what is
left of the run's deadline (app/llm/deadline.py).

In replay mode, a provider with no cassette for this request is skipped too: answers
recorded while Gemini had no key exist only for Ollama. Only when no provider has one
is the first `CassetteMissingError` raised.
"""

import logging
import time
from collections.abc import Callable, Sequence

from app.llm import deadline
from app.llm.errors import (
    AllProvidersUnavailableError,
    CassetteMissingError,
    ProviderUnavailableError,
)
from app.llm.types import ChatMessage, Provider, Reply

logger = logging.getLogger(__name__)

SHORT_WAIT_SECONDS = 60.0


class FallbackProvider:
    name = "fallback"

    def __init__(
        self,
        providers: Sequence[Provider],
        *,
        now: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        if not providers:
            raise ValueError("the fallback list needs at least one provider")
        self.providers = list(providers)
        self._now = now
        self._sleep = sleep
        self._resting: dict[int, tuple[float, ProviderUnavailableError]] = {}
        """Provider index -> (asked again from this time, the error that asked to wait)."""
        self.model = ",".join(f"{p.name}:{p.model}" for p in self.providers)

    def complete(self, messages: Sequence[ChatMessage]) -> Reply:
        self._wait_if_all_rest_briefly()
        failures: list[ProviderUnavailableError] = []
        missing: list[CassetteMissingError] = []
        for index, provider in enumerate(self.providers):
            resting = self._resting.get(index)
            if resting is not None:
                if self._now() < resting[0]:
                    failures.append(resting[1])
                    continue
                del self._resting[index]
            try:
                return provider.complete(messages)
            except ProviderUnavailableError as err:
                logger.warning(
                    "LLM provider %s unavailable (%s), trying the next", err.provider, err.reason
                )
                if err.retry_after is not None:
                    logger.warning(
                        "LLM provider %s asked to wait %.0f s: skipped until then",
                        err.provider,
                        err.retry_after,
                    )
                    self._resting[index] = (self._now() + err.retry_after, err)
                failures.append(err)
            except CassetteMissingError as err:
                missing.append(err)
        if missing:
            raise missing[0]
        raise AllProvidersUnavailableError(failures)

    def _wait_if_all_rest_briefly(self) -> None:
        if len(self._resting) < len(self.providers):
            return  # someone can be asked now
        wait = min(until for until, _ in self._resting.values()) - self._now()
        left = deadline.remaining()
        if left is not None and wait > left:
            return  # the run would be over before anyone answers: fail now, don't sleep
        if 0 < wait <= SHORT_WAIT_SECONDS:
            logger.warning("every LLM provider is resting: waiting %.0f s", wait)
            self._sleep(wait)
