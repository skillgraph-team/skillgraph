"""Tests for repeated evaluation runs (M9.2): numbered runs (`--run N`), a run that was
interrupted carries on where it stopped, and `eval.summary` turns every run into
`final.md` with the mean and spread of each number."""

import json
from pathlib import Path

import pytest

from eval import run as eval_run
from eval.ranking import RulesRanking
from eval.run import main
from eval.summary import main as summary_main
from eval.summary import spread


def test_a_numbered_run_goes_to_the_runs_folder(tmp_path: Path) -> None:
    assert main(["--system", "baseline", "--run", "2", "--out", str(tmp_path)]) == 0
    data = json.loads((tmp_path / "runs" / "baseline-2.json").read_text(encoding="utf-8"))
    assert data["run"] == 2 and data["profiles_scored"] == 17
    assert (tmp_path / "runs" / "baseline-2.md").exists()
    assert not list((tmp_path / "runs").glob("*.partial.jsonl"))


def test_an_interrupted_run_carries_on_without_redoing_finished_profiles(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ranked: list[str] = []

    class Breaks(RulesRanking):
        def __call__(self, profile):  # type: ignore[no-untyped-def]
            ranked.append(profile.id)
            if profile.id == "p12" and len(ranked) == 2:
                raise KeyboardInterrupt  # the run is killed during p12
            return super().__call__(profile)

    monkeypatch.setattr(eval_run, "RulesRanking", Breaks)
    args = ["--system", "baseline", "--profiles", "p01,p12", "--run", "1", "--out", str(tmp_path)]
    with pytest.raises(KeyboardInterrupt):
        main(args)
    assert len(list((tmp_path / "runs").glob("*.partial.jsonl"))) == 1
    assert main(args) == 0
    assert ranked == ["p01", "p12", "p12"]  # p01 was kept from the first try
    data = json.loads((tmp_path / "runs" / "baseline-1-subset.json").read_text(encoding="utf-8"))
    assert [p["profile_id"] for p in data["matching"]["profiles"]] == ["p01", "p12"]
    assert len(data["operations"]["jobs"]) == 4
    assert not list((tmp_path / "runs").glob("*.partial.jsonl"))


def test_spread_gives_mean_deviation_and_range() -> None:
    s = spread([0.5, 0.7, 0.6])
    assert s is not None
    assert round(s["mean"], 6) == 0.6 and (s["min"], s["max"], s["n"]) == (0.5, 0.7, 3)
    assert round(s["sd"], 6) == 0.1
    assert spread([None, None]) is None
    one = spread([0.4, None])
    assert one is not None and one["n"] == 1 and one["sd"] == 0.0


def test_summary_writes_final_tables_from_every_full_run(tmp_path: Path) -> None:
    for n in ("1", "2", "3"):
        assert main(["--system", "baseline", "--run", n, "--out", str(tmp_path)]) == 0
    # a quick subset is not a run of the whole evaluation: left out
    assert main(["--system", "baseline", "--run", "4", "--profiles", "p01", "--out",
                 str(tmp_path)]) == 0  # fmt: skip
    assert summary_main(["--out", str(tmp_path)]) == 0
    data = json.loads((tmp_path / "final.json").read_text(encoding="utf-8"))
    baseline = data["systems"]["baseline"]
    assert baseline["runs"] == [1, 2, 3]
    f1 = baseline["extraction"]["total"]["f1"]
    assert f1["n"] == 3 and f1["sd"] == 0.0  # the rules give the same answer every time
    assert "fr" in baseline["matching"]["by_language"]
    table = (tmp_path / "final.md").read_text(encoding="utf-8")
    for text in ("System A (rules)", "Precision@1", "Completion rate", "Coordination overhead"):
        assert text in table
    assert "System B" in table  # a system with no runs is listed as not run yet


def test_summary_without_runs_says_so(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert summary_main(["--out", str(tmp_path)]) == 1
    assert "no runs" in capsys.readouterr().err
