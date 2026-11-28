"""The fallback list (D-034): ask the providers in order, and move to the next one only
when the current one can't answer right now (`ProviderUnavailableError`: quota, rate
limit, busy, timeout, no connection).

A bad answer, or a setup mistake like a wrong key, never falls back: the first is the
client's job (one repair attempt), the second must be fixed, not hidden.
The `Reply` says which provider and model actually answered.

In replay mode, a provider with no cassette for this request is skipped too: answers
recorded while Gemini had no key exist only for Ollama. Only when no provider has one
is the first `CassetteMissingError` raised.
"""

import logging
from collections.abc import Sequence

from app.llm.errors import (
    AllProvidersUnavailableError,
    CassetteMissingError,
    ProviderUnavailableError,
)
from app.llm.types import ChatMessage, Provider, Reply

logger = logging.getLogger(__name__)


class FallbackProvider:
    name = "fallback"

    def __init__(self, providers: Sequence[Provider]) -> None:
        if not providers:
            raise ValueError("the fallback list needs at least one provider")
        self.providers = list(providers)
        self.model = ",".join(f"{p.name}:{p.model}" for p in self.providers)

    def complete(self, messages: Sequence[ChatMessage]) -> Reply:
        failures: list[ProviderUnavailableError] = []
        missing: list[CassetteMissingError] = []
        for provider in self.providers:
            try:
                return provider.complete(messages)
            except ProviderUnavailableError as err:
                logger.warning(
                    "LLM provider %s unavailable (%s), trying the next", err.provider, err.reason
                )
                failures.append(err)
            except CassetteMissingError as err:
                missing.append(err)
        if missing:
            raise missing[0]
        raise AllProvidersUnavailableError(failures)
