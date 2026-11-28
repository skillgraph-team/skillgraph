"""The HTTP POST every provider makes, with the same error rules and retries for all.

- 429 (rate limit, quota), 5xx (busy, broken), timeout, no connection: retried up to
  `retries` times, then `ProviderUnavailableError`, so the fallback list can move on.
- Any other 4xx (bad key, unknown model, bad request): `ProviderConfigError` at once.
- Wait between retries: the provider's `Retry-After` if it sends one, otherwise 2, 4, 8 s;
  never more than `MAX_WAIT_SECONDS`, so a daily quota doesn't block a request for hours.

Error messages carry the provider's own short error text, never the key or the prompt.
"""

from collections.abc import Callable
from typing import Any

import httpx

from app.llm.errors import ProviderConfigError, ProviderUnavailableError, UnavailableReason

MAX_WAIT_SECONDS = 30.0


def post_json(
    http: httpx.Client,
    url: str,
    payload: dict[str, Any],
    *,
    provider: str,
    headers: dict[str, str],
    timeout_seconds: float,
    retries: int,
    sleep: Callable[[float], None],
) -> Any:
    """POST `payload` as JSON and return the decoded JSON answer."""
    for attempt in range(retries + 1):
        try:
            return _post_once(http, url, payload, provider, headers, timeout_seconds)
        except _RetryableError as failure:
            if attempt == retries:
                raise failure.error from None
            sleep(failure.wait if failure.wait is not None else min(2.0 ** (attempt + 1), 30))
    raise AssertionError("unreachable")


class _RetryableError(Exception):
    def __init__(self, error: ProviderUnavailableError, wait: float | None = None) -> None:
        self.error = error
        self.wait = wait


def _post_once(
    http: httpx.Client,
    url: str,
    payload: dict[str, Any],
    provider: str,
    headers: dict[str, str],
    timeout_seconds: float,
) -> Any:
    try:
        response = http.post(url, json=payload, headers=headers, timeout=timeout_seconds)
    except httpx.TimeoutException as err:
        raise _RetryableError(
            ProviderUnavailableError(provider, "timeout", type(err).__name__)
        ) from err
    except httpx.TransportError as err:
        raise _RetryableError(ProviderUnavailableError(provider, "connection", str(err))) from err

    status = response.status_code
    if status == 429 or status >= 500:
        reason: UnavailableReason = "rate_limited" if status == 429 else "server_error"
        error = ProviderUnavailableError(provider, reason, f"HTTP {status} {_short(response)}")
        raise _RetryableError(error, _retry_after(response))
    if status >= 400:
        raise ProviderConfigError(
            f"{provider} answered HTTP {status}: {_short(response)}", status=status
        )
    try:
        return response.json()
    except ValueError as err:
        error = ProviderUnavailableError(provider, "server_error", "answer is not JSON")
        raise _RetryableError(error) from err


def _retry_after(response: httpx.Response) -> float | None:
    value = response.headers.get("Retry-After")
    try:
        return min(float(value), MAX_WAIT_SECONDS) if value else None
    except ValueError:  # an HTTP date instead of seconds: use our own wait
        return None


def _short(response: httpx.Response) -> str:
    return response.text[:200].replace("\n", " ")
