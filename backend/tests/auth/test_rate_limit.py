"""Tests for the failed-login counter (app/auth/rate_limit.py, M10.2)."""

from app.auth.rate_limit import FailureLimiter


class Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


def test_blocks_after_the_limit_until_the_oldest_failure_leaves_the_window() -> None:
    clock = Clock()
    limiter = FailureLimiter(max_failures=3, window_seconds=60, now=clock)
    for second in (0, 10, 20):
        clock.now = 1000 + second
        assert limiter.wait("a") is None
        limiter.fail("a")

    clock.now = 1030
    assert limiter.wait("a") == 30  # the first failure (at 1000) leaves the window at 1060
    clock.now = 1060
    assert limiter.wait("a") is None


def test_keys_are_counted_separately() -> None:
    limiter = FailureLimiter(max_failures=1, window_seconds=60, now=Clock())
    limiter.fail("a")
    assert limiter.wait("a") is not None
    assert limiter.wait("b") is None


def test_a_success_clears_the_count() -> None:
    limiter = FailureLimiter(max_failures=2, window_seconds=60, now=Clock())
    limiter.fail("a")
    limiter.clear("a")
    limiter.fail("a")
    assert limiter.wait("a") is None


def test_old_failures_are_forgotten_so_memory_stays_small() -> None:
    clock = Clock()
    limiter = FailureLimiter(max_failures=5, window_seconds=60, now=clock)
    for n in range(100):
        limiter.fail(f"user{n}")
    clock.now += 61
    limiter.fail("new")
    assert limiter.tracked() == 1
