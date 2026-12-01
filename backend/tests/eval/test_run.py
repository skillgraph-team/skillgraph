"""Tests for the evaluation command (M4.7, M9.1): one command runs any of the three systems
on the test profiles and writes the full results table. The agents' systems run on the
recorded fake of every agent, on one profile (`--profiles`)."""

import json
from pathlib import Path

import pytest

from eval.baseline import run_baseline
from eval.profiles import load_profiles
from eval.run import main
from tests.fixtures.llm.recorded_agents import RecordedAgents


def test_baseline_gives_rules_skills_for_a_profile() -> None:
    profile = next(p for p in load_profiles() if p.id == "p05")
    skills = {s.skill_id: s for s in run_baseline(profile)}
    assert skills["java"].status == "demonstrated"
    assert all(s.status != "assessed" for s in skills.values())


def test_one_command_writes_json_and_markdown_results(tmp_path: Path) -> None:
    assert main(["--system", "baseline", "--out", str(tmp_path)]) == 0
    data = json.loads((tmp_path / "baseline.json").read_text(encoding="utf-8"))
    assert data["system"] == "baseline"
    extraction = data["extraction"]
    assert len(extraction["profiles"]) == len(load_profiles())
    for key in ("precision", "recall", "f1", "status_accuracy", "confidence_accuracy"):
        assert 0 <= extraction["total"][key] <= 1
    assert set(extraction["by_language"]) == {"en", "fr"}
    ops = data["operations"]
    assert ops["usd"] == 0 and ops["seconds_total"] >= 0
    table = (tmp_path / "baseline.md").read_text(encoding="utf-8")
    assert "| Precision |" in table or "Precision" in table
    assert "p01" in table


def test_baseline_report_has_every_metric_and_each_language(tmp_path: Path) -> None:
    assert main(["--system", "baseline", "--out", str(tmp_path)]) == 0
    data = json.loads((tmp_path / "baseline.json").read_text(encoding="utf-8"))
    matching = data["matching"]
    for key in ("precision_at_1", "precision_at_2"):
        assert 0 <= matching["total"][key] <= 1
    assert set(matching["by_language"]) == {"en", "fr"}
    ops = data["operations"]
    assert ops["completion_rate"] == 1.0 and ops["failure_rate"] is None
    assert ops["llm_calls"] == 0 and ops["usd"] == 0
    table = (tmp_path / "baseline.md").read_text(encoding="utf-8")
    for heading in ("Skills found", "Matching", "Completion", "Coordination overhead"):
        assert heading in table
    assert "Arabic" in table  # the row says why there is nothing to score


def test_multi_agent_runs_profile_and_matching_with_one_provider(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("eval.run.make_provider", lambda only: RecordedAgents("en"))
    assert main(["--system", "multi", "--profiles", "p01", "--out", str(tmp_path)]) == 0
    data = json.loads((tmp_path / "multi-subset.json").read_text(encoding="utf-8"))
    assert data["profiles_scored"] == 1
    assert data["extraction"]["total"]["tp"] > 0
    assert len(data["matching"]["profiles"]) == 1
    ops = data["operations"]
    assert {j["job"] for j in ops["jobs"]} == {"profile", "matching"}
    assert ops["completion_rate"] == 1.0 and ops["failure_rate"] == 0.0
    assert ops["llm_calls"] > 0 and ops["coordination"]["agent_steps_per_posting"] > 1


def test_single_agent_has_no_extraction_of_its_own(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("eval.run.make_provider", lambda only: RecordedAgents("fr"))
    assert main(["--system", "single", "--profiles", "p12", "--out", str(tmp_path)]) == 0
    data = json.loads((tmp_path / "single-subset.json").read_text(encoding="utf-8"))
    assert data["extraction"] is None
    assert data["operations"]["coordination"]["agent_steps_per_posting"] == 1
    assert "no profile step of its own" in (tmp_path / "single-subset.md").read_text(
        encoding="utf-8"
    )


def test_unknown_profiles_are_refused(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--system", "baseline", "--profiles", "p99", "--out", str(tmp_path)]) == 1
    assert "p99" in capsys.readouterr().err
