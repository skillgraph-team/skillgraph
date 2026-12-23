"""Tests for the fallback list (D-034): the next provider is asked only when the current
one can't answer right now, never because of a bad answer."""

from pathlib import Path

import pytest
from pydantic import BaseModel

from app.llm import deadline
from app.llm.cassettes import CassetteProvider
from app.llm.client import LLMClient
from app.llm.errors import (
    AllProvidersUnavailableError,
    CassetteMissingError,
    InvalidOutputError,
    ProviderConfigError,
    ProviderUnavailableError,
)
from app.llm.fallback import FallbackProvider
from app.llm.types import ChatMessage
from tests.llm.fakes import ScriptedProvider

ASK = [ChatMessage(role="user", content="hi")]


class Answer(BaseModel):
    ok: bool


def test_first_provider_answers_and_the_second_is_never_asked() -> None:
    first = ScriptedProvider(['{"ok": true}'], name="gemini")
    second = ScriptedProvider([], name="ollama")

    reply = FallbackProvider([first, second]).complete(ASK)

    assert reply.provider == "gemini"
    assert second.requests == []


@pytest.mark.parametrize("reason", ["rate_limited", "server_error", "timeout", "connection"])
def test_unavailable_provider_falls_back_to_the_next(reason: str) -> None:
    first = ScriptedProvider([ProviderUnavailableError("gemini", reason)], name="gemini")
    second = ScriptedProvider(['{"ok": true}'], name="ollama", model="qwen")

    result = LLMClient(FallbackProvider([first, second])).complete(ASK, Answer)

    assert result.value.ok is True
    assert (result.calls[0].provider, result.calls[0].model) == ("ollama", "qwen")


def test_bad_answer_does_not_fall_back() -> None:
    first = ScriptedProvider(["nope", "still nope"], name="gemini")
    second = ScriptedProvider([], name="ollama")

    with pytest.raises(InvalidOutputError):
        LLMClient(FallbackProvider([first, second])).complete(ASK, Answer)

    assert second.requests == []


def test_configuration_error_does_not_fall_back() -> None:
    first = ScriptedProvider([ProviderConfigError("gemini answered HTTP 401")], name="gemini")
    second = ScriptedProvider([], name="ollama")

    with pytest.raises(ProviderConfigError):
        FallbackProvider([first, second]).complete(ASK)

    assert second.requests == []


def test_all_unavailable_raises_one_error_naming_each_failure() -> None:
    first = ScriptedProvider([ProviderUnavailableError("gemini", "rate_limited")], name="gemini")
    second = ScriptedProvider([ProviderUnavailableError("ollama", "connection")], name="ollama")

    with pytest.raises(AllProvidersUnavailableError) as caught:
        FallbackProvider([first, second]).complete(ASK)

    assert [(f.provider, f.reason) for f in caught.value.failures] == [
        ("gemini", "rate_limited"),
        ("ollama", "connection"),
    ]
    assert "gemini" in str(caught.value) and "ollama" in str(caught.value)


def test_needs_at_least_one_provider() -> None:
    with pytest.raises(ValueError):
        FallbackProvider([])


def test_replay_skips_a_provider_without_a_cassette(tmp_path: Path) -> None:
    """Recorded with Ollama only (no Gemini key), replayed with Gemini first in the list."""
    CassetteProvider(
        ScriptedProvider(['{"ok": true}'], name="ollama"), mode="record", cassette_dir=tmp_path
    ).complete(ASK)
    replay = FallbackProvider(
        [
            CassetteProvider(
                ScriptedProvider([], name="gemini"), mode="replay", cassette_dir=tmp_path
            ),
            CassetteProvider(
                ScriptedProvider([], name="ollama"), mode="replay", cassette_dir=tmp_path
            ),
        ]
    )

    assert replay.complete(ASK).provider == "ollama"


def test_replay_with_no_cassette_anywhere_names_the_first_missing_file(tmp_path: Path) -> None:
    replay = FallbackProvider(
        [
            CassetteProvider(
                ScriptedProvider([], name="gemini"), mode="replay", cassette_dir=tmp_path
            ),
            CassetteProvider(
                ScriptedProvider([], name="ollama"), mode="replay", cassette_dir=tmp_path
            ),
        ]
    )

    with pytest.raises(CassetteMissingError) as caught:
        replay.complete(ASK)

    assert caught.value.path.name.startswith("gemini__")


class Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


def test_a_provider_that_asked_to_wait_is_skipped_until_then() -> None:
    clock = Clock()
    first = ScriptedProvider(
        [ProviderUnavailableError("gemini", "rate_limited", "per day", retry_after=100.0)]
        + ['{"ok": true}'],
        name="gemini",
    )
    second = ScriptedProvider(['{"ok": 1}', '{"ok": 2}'], name="ollama")
    fallback = FallbackProvider([first, second], now=clock)

    assert fallback.complete(ASK).provider == "ollama"
    clock.now = 99.0
    assert fallback.complete(ASK).provider == "ollama"  # gemini not asked: still resting
    assert len(first.requests) == 1
    clock.now = 101.0
    assert fallback.complete(ASK).provider == "gemini"  # asked again after the wait


def test_a_provider_that_gave_no_wait_is_asked_again_next_time() -> None:
    first = ScriptedProvider(
        [ProviderUnavailableError("gemini", "server_error"), '{"ok": true}'], name="gemini"
    )
    second = ScriptedProvider(['{"ok": 1}'], name="ollama")
    fallback = FallbackProvider([first, second])

    assert fallback.complete(ASK).provider == "ollama"
    assert fallback.complete(ASK).provider == "gemini"


def test_when_every_provider_is_resting_the_error_says_so() -> None:
    clock = Clock()
    only = ScriptedProvider(
        [ProviderUnavailableError("gemini", "rate_limited", retry_after=60.0)], name="gemini"
    )
    slept: list[float] = []  # recorded, not waited for: this used to take a real minute
    fallback = FallbackProvider([only], now=clock, sleep=slept.append)
    with pytest.raises(AllProvidersUnavailableError):
        fallback.complete(ASK)
    with pytest.raises(AllProvidersUnavailableError) as caught:
        fallback.complete(ASK)  # not asked: resting
    assert slept == [60.0]
    assert len(only.requests) == 1
    assert caught.value.failures[0].reason == "rate_limited"


class SleepingClock(Clock):
    def __init__(self) -> None:
        super().__init__()
        self.slept: list[float] = []

    def sleep(self, seconds: float) -> None:
        self.slept.append(seconds)
        self.now += seconds


def test_when_every_provider_rests_for_a_short_while_the_call_waits_instead_of_failing() -> None:
    # Gemini alone (the cloud, D-008): a per-minute limit must not fail the run.
    clock = SleepingClock()
    only = ScriptedProvider(
        [ProviderUnavailableError("gemini", "rate_limited", retry_after=40.0), '{"ok": true}'],
        name="gemini",
    )
    fallback = FallbackProvider([only], now=clock, sleep=clock.sleep)
    with pytest.raises(AllProvidersUnavailableError):
        fallback.complete(ASK)
    clock.now = 10.0

    assert fallback.complete(ASK).provider == "gemini"
    assert clock.slept == [30.0]


def test_no_wait_past_the_runs_deadline() -> None:
    """Audit fix: the short wait used to sleep its whole length with 2 s of the run left."""
    clock = SleepingClock()
    only = ScriptedProvider(
        [ProviderUnavailableError("gemini", "rate_limited", retry_after=40.0), '{"ok": true}'],
        name="gemini",
    )
    fallback = FallbackProvider([only], now=clock, sleep=clock.sleep)
    with pytest.raises(AllProvidersUnavailableError):
        fallback.complete(ASK)
    with deadline.until(12.0, clock), pytest.raises(AllProvidersUnavailableError):
        fallback.complete(ASK)  # 40 s to wait, 12 s left
    assert clock.slept == []


def test_a_long_rest_still_fails_at_once() -> None:
    clock = SleepingClock()
    only = ScriptedProvider(
        [ProviderUnavailableError("gemini", "rate_limited", retry_after=60_000.0)], name="gemini"
    )
    fallback = FallbackProvider([only], now=clock, sleep=clock.sleep)
    with pytest.raises(AllProvidersUnavailableError):
        fallback.complete(ASK)
    with pytest.raises(AllProvidersUnavailableError):
        fallback.complete(ASK)  # the daily quota: no point waiting hours
    assert clock.slept == [] and len(only.requests) == 1


def test_no_wait_while_another_provider_can_answer() -> None:
    clock = SleepingClock()
    first = ScriptedProvider(
        [ProviderUnavailableError("gemini", "rate_limited", retry_after=40.0)], name="gemini"
    )
    second = ScriptedProvider(['{"ok": 1}', '{"ok": 2}'], name="ollama")
    fallback = FallbackProvider([first, second], now=clock, sleep=clock.sleep)
    assert fallback.complete(ASK).provider == "ollama"
    assert fallback.complete(ASK).provider == "ollama"
    assert clock.slept == []
