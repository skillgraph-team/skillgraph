"""Errors raised by the LLM package. Each has a `code` the API can send back (never the
message itself, which is for developers and logs).

Which errors move on to the next provider (D-034): only `ProviderUnavailableError`,
which means "this provider can't answer right now". A bad answer or a setup mistake
never falls back.
"""

from pathlib import Path
from typing import Literal

UnavailableReason = Literal["rate_limited", "server_error", "timeout", "connection"]


class LLMError(Exception):
    code = "llm_error"


class ProviderUnavailableError(LLMError):
    """Rate limit or quota used up (429), provider busy or broken (5xx), timeout, or no
    connection. Retrying later, or asking another provider, may work."""

    code = "llm_unavailable"

    def __init__(
        self,
        provider: str,
        reason: UnavailableReason,
        detail: str = "",
        *,
        retry_after: float | None = None,
    ) -> None:
        super().__init__(f"{provider} can't answer now ({reason}){': ' + detail if detail else ''}")
        self.provider = provider
        self.reason = reason
        self.retry_after = retry_after
        """Seconds the provider asked us to wait (a used-up daily quota: hours), if it said."""


class AllProvidersUnavailableError(LLMError):
    """Every provider in the list was unavailable."""

    code = "llm_unavailable"

    def __init__(self, failures: list[ProviderUnavailableError]) -> None:
        names = ", ".join(f"{f.provider} ({f.reason})" for f in failures)
        super().__init__(f"no LLM provider could answer: {names}")
        self.failures = failures


class ProviderConfigError(LLMError):
    """A setup mistake: missing or wrong key, unknown model or provider, bad request.
    Retrying won't help; someone has to fix the configuration. `status` is the HTTP
    status when the provider answered with one."""

    code = "llm_misconfigured"

    def __init__(self, message: str, status: int | None = None) -> None:
        super().__init__(message)
        self.status = status


class InvalidOutputError(LLMError):
    """The answer didn't match the expected shape, even after one repair attempt.
    `raw` is the last answer and `errors` what was wrong with it: log them only at debug
    level, since answers can quote CVs."""

    code = "llm_invalid_output"

    def __init__(self, model_name: str, errors: str, raw: str) -> None:
        super().__init__(f"LLM answer is not a valid {model_name}, even after one repair attempt")
        self.errors = errors
        self.raw = raw


class CassetteMissingError(LLMError):
    """Replay mode, and no saved answer for this exact request."""

    code = "llm_cassette_missing"

    def __init__(self, path: Path) -> None:
        super().__init__(
            f"no cassette at {path}: run once with LLM_MODE=record to save the answer "
            "(the request changed if a prompt, model or provider changed)"
        )
        self.path = path
