"""Tests for the run limits (M5.4): calls, tokens and time are counted across a run, and
the next call is refused once a limit is reached."""

import pytest
from pydantic import BaseModel, ValidationError

from app.agents.runtime.limits import RunBudget, RunLimitError, RunLimits, Usage
from app.llm.errors import ProviderUnavailableError
from app.llm.types import ChatMessage
from tests.llm.fakes import ScriptedProvider

ASK = [ChatMessage(role="user", content="hi")]
OK = '{"ok": true}'


class Answer(BaseModel):
    ok: bool


class Clock:
    def __init__(self) -> None:
        self.now = 100.0

    def __call__(self) -> float:
        return self.now


def test_calls_are_counted_and_the_call_after_the_limit_is_refused() -> None:
    provider = ScriptedProvider([OK, OK, OK])
    budget = RunBudget(RunLimits(max_llm_calls=2))
    llm = budget.client(provider)
    llm.complete(ASK, Answer)
    llm.complete(ASK, Answer)

    with pytest.raises(RunLimitError) as caught:
        llm.complete(ASK, Answer)
    assert caught.value.reason == "max_llm_calls"
    assert len(provider.requests) == 2  # the third call never reached the provider
    assert budget.used == Usage(llm_calls=2, tokens_in=20, tokens_out=10)


def test_a_repair_counts_as_a_call() -> None:
    budget = RunBudget()
    budget.client(ScriptedProvider(["not json", OK])).complete(ASK, Answer)
    assert budget.used.llm_calls == 2


def test_a_failed_call_still_counts() -> None:
    budget = RunBudget()
    llm = budget.client(ScriptedProvider([ProviderUnavailableError("gemini", "timeout")]))
    with pytest.raises(ProviderUnavailableError):
        llm.complete(ASK, Answer)
    assert budget.used == Usage(llm_calls=1)


def test_tokens_limit() -> None:
    budget = RunBudget(RunLimits(max_tokens=20))  # the fake uses 15 tokens per call
    llm = budget.client(ScriptedProvider([OK, OK, OK]))
    llm.complete(ASK, Answer)
    llm.complete(ASK, Answer)  # 15 < 20: allowed, and ends at 30
    with pytest.raises(RunLimitError) as caught:
        llm.complete(ASK, Answer)
    assert caught.value.reason == "max_tokens"


def test_time_limit() -> None:
    clock = Clock()
    budget = RunBudget(RunLimits(max_seconds=60), clock=clock)
    budget.check()
    clock.now += 59.9
    budget.check()
    clock.now += 0.1
    with pytest.raises(RunLimitError) as caught:
        budget.check()
    assert caught.value.reason == "max_time"
    assert caught.value.code == "max_time"


def test_limits_must_be_positive() -> None:
    with pytest.raises(ValidationError):
        RunLimits(max_llm_calls=0)
    with pytest.raises(ValidationError):
        RunLimits(max_seconds=0)


def test_each_call_gets_the_time_left_in_the_run() -> None:
    from app.llm import deadline

    seen: list[float | None] = []

    class Recorder(ScriptedProvider):
        def complete(self, messages):  # type: ignore[no-untyped-def]
            seen.append(deadline.remaining())
            return super().complete(messages)

    clock = Clock()
    budget = RunBudget(RunLimits(max_seconds=60), clock=clock)
    clock.now += 20
    budget.client(Recorder([OK])).complete(ASK, Answer)
    assert seen == [40.0]
    assert deadline.remaining() is None  # only inside the call
