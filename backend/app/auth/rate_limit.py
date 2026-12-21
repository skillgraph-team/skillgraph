"""Counts failed logins and says when to refuse more (M10.2).

    limiter = get_login_limiter()
    wait = limiter.wait("email:a@b.c")      # None, or seconds until a try is allowed again
    limiter.fail("email:a@b.c")             # after a wrong password (or an unknown email)
    limiter.clear("email:a@b.c")            # after a successful login

A key (an email, or a client address) is blocked once it has `max_failures` failures in
the last `window_seconds`, until the oldest of them leaves the window. The counts live in
this process's memory: the API runs as one process (D-035), and a restart forgets them,
which is fine for a limit meant to slow down guessing, not to lock accounts for good.
Old failures are dropped as new ones come in, so memory stays bounded: the full sweep of
every key runs at most once every `PRUNE_SECONDS`, not on every failure (with many keys,
a sweep per failure slowed every login down under the lock).
"""

import threading
import time
from collections import deque
from collections.abc import Callable
from functools import lru_cache

from app.config import get_settings

PRUNE_SECONDS = 60.0


class FailureLimiter:
    def __init__(
        self,
        *,
        max_failures: int,
        window_seconds: float,
        now: Callable[[], float] = time.monotonic,
    ) -> None:
        self._max = max_failures
        self._window = window_seconds
        self._now = now
        self._failures: dict[str, deque[float]] = {}
        self._lock = threading.Lock()
        self._pruned_at = now()

    def wait(self, key: str) -> float | None:
        """Seconds until `key` may try again, or None if it may try now."""
        with self._lock:
            times = self._recent(key)
            if len(times) < self._max:
                return None
            return times[0] + self._window - self._now()

    def fail(self, key: str) -> None:
        with self._lock:
            if self._now() - self._pruned_at >= PRUNE_SECONDS:
                self._forget_old()
            self._failures.setdefault(key, deque()).append(self._now())

    def clear(self, key: str) -> None:
        with self._lock:
            self._failures.pop(key, None)

    def tracked(self) -> int:
        """How many keys have recent failures (for tests)."""
        with self._lock:
            self._forget_old()
            return len(self._failures)

    def _recent(self, key: str) -> deque[float]:
        times = self._failures.get(key, deque())
        while times and times[0] <= self._now() - self._window:
            times.popleft()
        return times

    def _forget_old(self) -> None:
        self._pruned_at = self._now()
        for key in [k for k, times in self._failures.items() if not self._recent(k)]:
            del self._failures[key]


class LoginLimiter:
    """The two counters a login checks: per email and per client address."""

    def __init__(self, by_email: FailureLimiter, by_address: FailureLimiter) -> None:
        self.by_email = by_email
        self.by_address = by_address

    def wait(self, email: str, address: str) -> float | None:
        waits = [w for w in (self.by_email.wait(email), self.by_address.wait(address)) if w]
        return max(waits) if waits else None

    def fail(self, email: str, address: str) -> None:
        self.by_email.fail(email)
        self.by_address.fail(address)

    def succeed(self, email: str) -> None:
        self.by_email.clear(email)


@lru_cache
def get_login_limiter() -> LoginLimiter:
    """The app's one login limiter (tests reset it with `get_login_limiter.cache_clear()`)."""
    s = get_settings()
    return LoginLimiter(
        FailureLimiter(max_failures=s.login_max_failures, window_seconds=s.login_window_seconds),
        FailureLimiter(
            max_failures=s.login_max_failures_per_address,
            window_seconds=s.login_window_seconds,
        ),
    )
