"""The HTTP POST every provider makes, with the same error rules and retries for all.

- 429 (rate limit, quota), 5xx (busy, broken), timeout, no connection: retried up to
  `retries` times, then `ProviderUnavailableError`, so the fallback list can move on.
- Any other 4xx (bad key, unknown model, bad request): `ProviderConfigError` at once.
- Wait between retries: the wait the provider asks for (a `Retry-After` header, or
  Gemini's `retryDelay` in the answer) if it gives one, otherwise 2, 4, 8 s; never more
  than `MAX_WAIT_SECONDS`, so a daily quota doesn't block a request for hours. The error
  keeps the whole wait asked for (`retry_after`), so the fallback list can skip this
  provider until then (app/llm/fallback.py).

Error messages carry the provider's own short error text, never the key or the prompt.
"""

import math
from collections.abc import Callable
from typing import Any

import httpx

from app.llm import deadline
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
    """POST `payload` as JSON and return the decoded JSON answer. Inside a run, nothing
    goes past the run's deadline (app/llm/deadline.py)."""
    for attempt in range(retries + 1):
        left = deadline.remaining()
        if left is not None and left <= 0:
            raise ProviderUnavailableError(provider, "timeout", "the run's time limit was reached")
        timeout = timeout_seconds if left is None else min(timeout_seconds, left)
        try:
            return _post_once(http, url, payload, provider, headers, timeout)
        except _RetryableError as failure:
            wait = failure.wait if failure.wait is not None else min(2.0 ** (attempt + 1), 30)
            left = deadline.remaining()
            if attempt == retries or (left is not None and wait >= left):
                raise failure.error from None
            sleep(wait)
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
        asked = _asked_wait(response)
        error = ProviderUnavailableError(
            provider, reason, f"HTTP {status} {_short(response)}", retry_after=asked
        )
        raise _RetryableError(error, min(asked, MAX_WAIT_SECONDS) if asked is not None else None)
    if status >= 400:
        raise ProviderConfigError(
            f"{provider} answered HTTP {status}: {_short(response)}", status=status
        )
    try:
        return response.json()
    except ValueError as err:
        error = ProviderUnavailableError(provider, "server_error", "answer is not JSON")
        raise _RetryableError(error) from err


def _asked_wait(response: httpx.Response) -> float | None:
    """Seconds the provider asks us to wait: `Retry-After`, or Gemini's `retryDelay`."""
    value = response.headers.get("Retry-After")
    if value:
        return _seconds(value)  # an HTTP date instead of seconds: None, use our own wait
    try:
        body = response.json()
    except ValueError:
        return None
    errors = body if isinstance(body, list) else [body]
    for item in errors:
        error = item.get("error") if isinstance(item, dict) else None
        details = error.get("details") if isinstance(error, dict) else None
        for detail in details if isinstance(details, list) else []:
            delay = detail.get("retryDelay") if isinstance(detail, dict) else None
            if isinstance(delay, str) and delay.endswith("s"):
                return _seconds(delay[:-1])
    return None


def as_dict(value: Any) -> dict[str, Any]:
    """`value` if it's a JSON object, else an empty one: a provider's answer of an
    unexpected shape becomes an empty answer (the client repairs it), never a crash."""
    return value if isinstance(value, dict) else {}


def _seconds(value: str) -> float | None:
    """A wait in seconds, or None if it isn't one: `float()` also accepts "inf", "nan"
    and negative numbers, which would make us sleep forever or crash."""
    try:
        seconds = float(value)
    except ValueError:
        return None
    return seconds if math.isfinite(seconds) and seconds >= 0 else None


def _short(response: httpx.Response) -> str:
    return response.text[:200].replace("\n", " ")
