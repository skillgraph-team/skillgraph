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
    assert watch.rate_limited == 1 and "rate_limited" in watch.last_limit
    assert (watch.name, watch.model) == ("flaky", "fixture")


def test_a_rate_limit_inside_the_fallback_list_counts_too() -> None:
    from app.llm.fallback import FallbackProvider

    watch = QuotaWatch(
        FallbackProvider([Flaky({1: ProviderUnavailableError("flaky", "rate_limited")})])
    )
    with pytest.raises(Exception, match="rate_limited"):
        watch.complete(MESSAGES)
    assert watch.rate_limited == 1


class FakeTime:
    def __init__(self) -> None:
        self.now = 100.0

    def __call__(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.now += seconds


def test_pacing_spaces_calls_and_its_waits_leave_the_clock() -> None:
    fake = FakeTime()
    watch = QuotaWatch(Flaky({}), min_interval=4.0, now=fake, sleep=fake.sleep)
    watch.complete(MESSAGES)  # the first call doesn't wait
    fake.now += 1.0  # the agent works for 1 s
    watch.complete(MESSAGES)  # waits 3 s
    fake.now += 10.0
    watch.complete(MESSAGES)  # already 10 s apart: no wait
    assert watch.waited == 3.0
    assert fake.now == 114.0
    assert watch.clock() == 111.0  # the clock the run limits and timings use


def test_without_pacing_nothing_waits() -> None:
    fake = FakeTime()
    watch = QuotaWatch(Flaky({}), now=fake, sleep=fake.sleep)
    for _ in range(3):
        watch.complete(MESSAGES)
    assert watch.waited == 0.0 and watch.clock() == fake.now


def test_a_paced_run_records_the_pause_and_keeps_it_out_of_the_times(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("eval.run.RETRY", NO_WAIT)
    monkeypatch.setattr("eval.run.make_provider", lambda only: RecordedAgents("en"))
    fake = FakeTime()
    sleeps: list[float] = []

    def sleep(seconds: float) -> None:  # pacing without waiting: only the clock moves
        sleeps.append(seconds)
        fake.sleep(seconds)

    monkeypatch.setattr("eval.quota.time.monotonic", fake)
    monkeypatch.setattr("eval.quota.time.sleep", sleep)
    args = ["--system", "multi", "--profiles", "p01", "--out", str(tmp_path), "--pace", "60"]
    assert main(args) == 0
    data = json.loads((tmp_path / "multi-subset.json").read_text(encoding="utf-8"))
    assert data["pacing"]["seconds_between_calls"] == 60.0
    assert len(sleeps) > 3 and data["pacing"]["seconds_waited"] == pytest.approx(sum(sleeps))
    # a minute per call went by on the clock, but not in the jobs' times
    assert fake.now - 100.0 >= 60 * len(sleeps)
    assert data["operations"]["seconds_total"] == 0.0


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
    args = ["--system", "multi", "--profiles", "p01,p03", "--run", "1", "--out", str(tmp_path)]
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
    assert not (runs / "multi-1-subset.json").exists()
    kept = (runs / "multi-1-subset.partial.jsonl").read_text(encoding="utf-8").splitlines()
    assert [json.loads(line)["profile_id"] for line in kept] == ["p01"]

    # The next day: the run carries on with p03 and writes the results.
    monkeypatch.setattr("eval.run.make_provider", lambda only: RecordedAgents("en"))
    assert main(args) == 0
    data = json.loads((runs / "multi-1-subset.json").read_text(encoding="utf-8"))
    # 2 profiles × 2 jobs each (the profile, then matching), every one completed
    assert data["operations"]["jobs_completed"] == data["operations"]["jobs_run"] == 4


def test_the_watch_counts_which_model_answered() -> None:
    from app.llm.fallback import FallbackProvider

    class Other(Flaky):
        name = "other"
        model = "small"

        def complete(self, messages):  # type: ignore[no-untyped-def]
            return Reply(provider="other", model="small", text="{}", source="cassette")

    first = Flaky({2: ProviderUnavailableError("flaky", "rate_limited")})
    watch = QuotaWatch(FallbackProvider([first, Other({})]))
    for _ in range(3):
        watch.complete(MESSAGES)
    assert watch.answered_by == {"flaky:fixture": 2, "other:small": 1}
    assert watch.rate_limited == 0  # the fallback answered: nothing to stop for


def test_the_report_says_which_model_answered_each_call_even_after_a_resume(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("eval.run.RETRY", NO_WAIT)
    args = ["--system", "multi", "--profiles", "p01,p03", "--run", "1", "--out", str(tmp_path)]
    counter = QuotaAfter(10**6)
    monkeypatch.setattr("eval.run.make_provider", lambda only: counter)
    assert main([*args[:3], "p01", *args[4:], "--out", str(tmp_path / "probe")]) == 0
    per_profile = counter.calls

    monkeypatch.setattr("eval.run.make_provider", lambda only: QuotaAfter(per_profile + 1))
    assert main(args) == QUOTA_STOPPED
    monkeypatch.setattr("eval.run.make_provider", lambda only: RecordedAgents("en"))
    assert main(args) == 0

    data = json.loads((tmp_path / "runs" / "multi-1-subset.json").read_text(encoding="utf-8"))
    answered = data["answered_by"]
    model = f"{RecordedAgents('en').name}:{RecordedAgents('en').model}"
    assert answered["profiles"]["p01"] == {model: per_profile}  # from the first try
    assert answered["total"] == {model: sum(sum(p.values()) for p in answered["profiles"].values())}
    md = (tmp_path / "runs" / "multi-1-subset.md").read_text(encoding="utf-8")
    assert "Answered by:" in md
