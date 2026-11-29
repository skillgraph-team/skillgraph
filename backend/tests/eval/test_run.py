"""Tests for the evaluation command (M4.7): one command runs the rule-based baseline on
every test profile and writes a results table."""

import json
from pathlib import Path

import pytest

from eval.baseline import run_baseline
from eval.profiles import load_profiles
from eval.run import main


def test_baseline_gives_rules_skills_for_a_profile() -> None:
    profile = next(p for p in load_profiles() if p.id == "p05")
    skills = {s.skill_id: s for s in run_baseline(profile)}
    assert skills["java"].status == "demonstrated"
    assert all(s.status != "assessed" for s in skills.values())


def test_one_command_writes_json_and_markdown_results(tmp_path: Path) -> None:
    assert main(["--system", "baseline", "--out", str(tmp_path)]) == 0
    data = json.loads((tmp_path / "baseline.json").read_text(encoding="utf-8"))
    assert data["system"] == "baseline"
    assert len(data["profiles"]) == len(load_profiles())
    for key in ("precision", "recall", "f1", "status_accuracy", "confidence_accuracy"):
        assert 0 <= data["total"][key] <= 1
    assert set(data["by_language"]) == {"en", "fr"}
    assert data["cost"]["usd"] == 0 and data["cost"]["seconds_total"] >= 0
    table = (tmp_path / "baseline.md").read_text(encoding="utf-8")
    assert "| Precision |" in table or "Precision" in table
    assert "p01" in table


@pytest.mark.parametrize("system", ["single", "multi"])
def test_systems_not_built_yet_are_refused_clearly(
    system: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["--system", system, "--out", str(tmp_path)]) == 2
    assert "not available yet" in capsys.readouterr().err
    assert not list(tmp_path.iterdir())
