"""Tests for the failure-recovery experiment (M9.3): a provider that fails a fixed share
of LLM calls, the evaluation run with it (`--inject-failures`), and the recovery table
(`eval.recovery`) that compares each failure rate with the same profiles' runs without
injected failures. The LLM is the recorded fake of every agent."""

import json
from pathlib import Path

import pytest

from app.agents.runtime.orchestrator import RetryPolicy
from app.llm.errors import ProviderUnavailableError
from app.llm.types import ChatMessage
from eval.faults import FaultyProvider
from eval.recovery import main as recovery_main
from eval.run import main
from tests.fixtures.llm.recorded_agents import RecordedAgents

NO_WAIT = RetryPolicy(first_wait=0)
MESSAGES = [ChatMessage(role="system", content="s"), ChatMessage(role="user", content="u")]


class Echo:
    name = "echo"
    model = "fixture"

    def complete(self, messages):  # type: ignore[no-untyped-def]
        from app.llm.types import Reply

        return Reply(provider="echo", model="fixture", text="{}", source="cassette")


def outcomes(provider: FaultyProvider, calls: int) -> list[str]:
    out = []
    for _ in range(calls):
        try:
            reply = provider.complete(MESSAGES)
            out.append("ok" if reply.text == "{}" else "invalid")
        except ProviderUnavailableError:
            out.append("unavailable")
    return out


def test_rate_zero_changes_nothing_and_rate_one_fails_every_call() -> None:
    assert set(outcomes(FaultyProvider(Echo(), rate=0.0), 20)) == {"ok"}
    every = FaultyProvider(Echo(), rate=1.0)
    assert set(outcomes(every, 40)) == {"unavailable", "invalid"}
    assert every.injected == every.calls == 40


def test_the_same_seed_fails_the_same_calls() -> None:
    a = outcomes(FaultyProvider(Echo(), rate=0.3, seed=7), 50)
    b = outcomes(FaultyProvider(Echo(), rate=0.3, seed=7), 50)
    assert a == b and 5 <= a.count("ok") <= 45 and "ok" in a


def test_a_run_with_injected_failures_records_them(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("eval.run.make_provider", lambda only: RecordedAgents("en"))
    monkeypatch.setattr("eval.run.RETRY", NO_WAIT)  # same 3 attempts, no waiting
    args = ["--system", "multi", "--profiles", "p01", "--run", "1", "--out", str(tmp_path)]
    assert main([*args, "--inject-failures", "1.0"]) == 0
    data = json.loads(
        (tmp_path / "runs" / "multi-1-faults100-subset.json").read_text(encoding="utf-8")
    )
    faults = data["faults"]
    assert faults["rate"] == 1.0 and faults["injected"] == faults["calls"] > 0
    ops = data["operations"]
    assert ops["failure_rate"] == 1.0
    assert "p01 profile: failed" in ops["not_completed"]  # every Evidence batch failed
    assert data["matching"]["profiles"][0]["ranked"]  # matching fell back to the rules


def test_recovery_compares_each_rate_with_the_runs_without_failures(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr("eval.run.make_provider", lambda only: RecordedAgents("en"))
    monkeypatch.setattr("eval.run.RETRY", NO_WAIT)
    for system in ("multi", "single"):
        args = ["--system", system, "--profiles", "p01,p02", "--out", str(tmp_path)]
        assert main([*args, "--run", "1"]) == 0
        assert main([*args, "--run", "1", "--inject-failures", "0.3", "--seed", "1"]) == 0
    assert recovery_main(["--out", str(tmp_path)]) == 0
    data = json.loads((tmp_path / "recovery.json").read_text(encoding="utf-8"))
    rows = {(r["system"], r["rate"]) for r in data["rows"]}
    assert rows == {("multi", 0.0), ("multi", 0.3), ("single", 0.0), ("single", 0.3)}
    clean = next(r for r in data["rows"] if r["system"] == "multi" and r["rate"] == 0.0)
    assert clean["completion_rate"] == 1.0 and clean["profiles"] == ["p01", "p02"]
    table = (tmp_path / "recovery.md").read_text(encoding="utf-8")
    assert "Injected failure rate" in table and "System C" in table
    # final.md leaves out runs with injected failures, even of every profile
    runs = tmp_path / "runs"
    full = runs / "multi-2-faults30.json"
    full.write_text(
        (runs / "multi-1-faults30-subset.json").read_text(encoding="utf-8"), encoding="utf-8"
    )
    from eval.summary import load_runs

    assert load_runs(runs) == {}


def test_recovery_without_fault_runs_says_so(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert recovery_main(["--out", str(tmp_path)]) == 1
    assert "no runs with injected failures" in capsys.readouterr().err
