"""The time by which the current LLM call must be over: the end of the run's time budget.

    with deadline.until(at, clock):   # set by the run's budget (app/agents/runtime/limits.py)
        provider.complete(messages)   # app/llm/providers/http.py reads deadline.remaining()

Inside a call, the HTTP layer starts no attempt once the deadline has passed, never waits
longer than the time left (each attempt's timeout and the wait before a retry), and
otherwise reports the provider as unavailable (`timeout`), so the fallback list moves on
and the run's own check stops it. Without this a dry run took 15 minutes against a
5-minute budget (decided 2026-12-14). Outside a run there is no deadline (`None`).

A context variable, so each thread and each async task has its own.
"""

import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar

Clock = Callable[[], float]

_current: ContextVar[tuple[float, Clock] | None] = ContextVar("llm_deadline", default=None)


@contextmanager
def until(at: float, clock: Clock = time.monotonic) -> Iterator[None]:
    """Calls made inside the block must be over by `at` (a time on `clock`)."""
    token = _current.set((at, clock))
    try:
        yield
    finally:
        _current.reset(token)


def remaining() -> float | None:
    """Seconds left before the deadline (0 or less: passed), or None outside a run."""
    value = _current.get()
    if value is None:
        return None
    at, clock = value
    return at - clock()
