"""Tests for the quota guard (eval/quota.py): when the hosted model's quota runs out
mid-run, the run stops and keeps only the profiles finished before it, instead of
scoring the rest as agent failures. Started again later, it carries on."""

import json
from pathlib import Path

import pytest

from app.agents.runtime.orchestrator import RetryPolicy
from app.llm.errors import ProviderUnavailableError
from app.llm.types import ChatMessage, Reply
from eval.quota import QuotaWatch
from eval.run import QUOTA_STOPPED, main
from tests.fixtures.llm.recorded_agents import RecordedAgents

NO_WAIT = RetryPolicy(first_wait=0)
MESSAGES = [ChatMessage(role="user", content="u")]


class Flaky:
    """Answers, except with the given error on the listed calls (1-based)."""

    name = "flaky"
    model = "fixture"

    def __init__(self, failing: dict[int, ProviderUnavailableError]) -> None:
        self.failing = failing
        self.calls = 0

    def complete(self, messages):  # type: ignore[no-untyped-def]
        self.calls += 1
        if self.calls in self.failing:
            raise self.failing[self.calls]
        return Reply(provider="flaky", model="fixture", text="{}", source="cassette")


def test_only_rate_limits_count_and_the_error_still_reaches_the_caller() -> None:
    watch = QuotaWatch(
        Flaky(
            {
                1: ProviderUnavailableError("flaky", "timeout"),
                2: ProviderUnavailableError("flaky", "rate_limited"),
            }
        )
    )
    for _ in range(2):
        with pytest.raises(ProviderUnavailableError):
            watch.complete(MESSAGES)
    assert watch.complete(MESSAGES).text == "{}"
    assert watch.rate_limited == 1
    assert (watch.name, watch.model) == ("flaky", "fixture")


def test_a_rate_limit_inside_the_fallback_list_counts_too() -> None:
    from app.llm.fallback import FallbackProvider

    watch = QuotaWatch(
        FallbackProvider([Flaky({1: ProviderUnavailableError("flaky", "rate_limited")})])
    )
    with pytest.raises(Exception, match="rate_limited"):
        watch.complete(MESSAGES)
    assert watch.rate_limited == 1


class QuotaAfter:
    """The recorded agents, until call `n`; from then on, every call is rate limited."""

    name = "recorded"
    model = "fixture"

    def __init__(self, n: int) -> None:
        self.inner = RecordedAgents("en")
        self.n = n
        self.calls = 0

    def complete(self, messages):  # type: ignore[no-untyped-def]
        self.calls += 1
        if self.calls >= self.n:
            raise ProviderUnavailableError("recorded", "rate_limited", "quota")
        return self.inner.complete(messages)


def test_a_used_up_quota_stops_the_run_and_a_later_run_carries_on(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr("eval.run.RETRY", NO_WAIT)
    args = ["--system", "single", "--profiles", "p01,p03", "--run", "1", "--out", str(tmp_path)]
    runs = tmp_path / "runs"

    # A full profile's worth of calls first, to learn how many one profile needs.
    counter = QuotaAfter(10**6)
    monkeypatch.setattr("eval.run.make_provider", lambda only: counter)
    assert main([*args[:3], "p01", *args[4:], "--out", str(tmp_path / "probe")]) == 0
    per_profile = counter.calls

    # The quota runs out during the second profile: p01 is kept, p03 isn't scored.
    monkeypatch.setattr("eval.run.make_provider", lambda only: QuotaAfter(per_profile + 1))
    assert main(args) == QUOTA_STOPPED
    assert "quota" in capsys.readouterr().err
    assert not (runs / "single-1-subset.json").exists()
    kept = (runs / "single-1-subset.partial.jsonl").read_text(encoding="utf-8").splitlines()
    assert [json.loads(line)["profile_id"] for line in kept] == ["p01"]

    # The next day: the run carries on with p03 and writes the results.
    monkeypatch.setattr("eval.run.make_provider", lambda only: RecordedAgents("en"))
    assert main(args) == 0
    data = json.loads((runs / "single-1-subset.json").read_text(encoding="utf-8"))
    assert data["operations"]["jobs_completed"] == data["operations"]["jobs_run"] == 2
