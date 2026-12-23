"""Tests for the check of code reading (M18.6, eval/code_reading.py), offline.

- The made-up repos are well formed: known skills, a reason each, fake accounts only.
- Scoring: found, missed, wrong, forbidden and misjudged skills land in the right place.
- "Before" is the same repos without their code files.
- With a model that judges like the rules, the agents give the rules' answer.
"""

import json
from pathlib import Path

import pytest

from app.agents.runtime.orchestrator import RetryPolicy
from app.skills.index import SkillIndex
from app.skills.taxonomy import read_taxonomy
from eval.code_cases import CodeCase, load_cases, without_code
from eval.code_reading import agents_skills, main, rules_skills
from eval.code_scoring import FoundSkill, score, totals
from eval.profiles import FAKE_GITHUB_PREFIX
from eval.quota import QuotaWatch
from tests.services.test_build_profile_workflow import RecordedLLM

CASES = load_cases()
INDEX = SkillIndex.from_csv()


def small_case() -> CodeCase:
    return CodeCase.model_validate(
        {
            "id": "c00",
            "language": "en",
            "about": "",
            "traps": [],
            "github": {"username": "skillgraph-fake-c00", "repos": []},
            "expected": {
                "python": {"judgement": "supports", "reason": "r"},
                "redis": {"judgement": "weak", "reason": "r"},
                "docker": {"judgement": "supports", "reason": "r"},
                "sqlite": {"judgement": "at_most_weak", "reason": "r"},
            },
            "forbidden": {"kafka": "r"},
        }
    )


def found(**judgements: str) -> dict[str, FoundSkill]:
    return {
        s: FoundSkill(judgement=j, basis=["repo_code"])  # type: ignore[arg-type]
        for s, j in judgements.items()
    }


# --- the data ----------------------------------------------------------------------------------


def test_every_case_is_made_up_and_labelled_with_known_skills() -> None:
    known = {s.id for s in read_taxonomy().skills}
    assert len(CASES) >= 8
    for case in CASES:
        assert case.github.username == f"{FAKE_GITHUB_PREFIX}{case.id}"
        assert all(r.owner.startswith(FAKE_GITHUB_PREFIX) for r in case.github.repos)
        assert set(case.expected) | set(case.forbidden) <= known
        assert not set(case.expected) & set(case.forbidden)
        assert all(e.reason for e in case.expected.values()) and all(case.forbidden.values())


def test_without_code_empties_only_the_code_files() -> None:
    case = CASES[0]
    before = without_code(case)
    assert case.github.repos[0].code_files, "the original is not changed"
    assert not any(r.code_files for r in before.github.repos)
    assert before.github.repos[0].dependency_files == case.github.repos[0].dependency_files


# --- scoring -----------------------------------------------------------------------------------


def test_each_skill_lands_in_the_right_place() -> None:
    row = score(small_case(), found(python="supports", redis="supports", kafka="weak", go="weak"))
    assert row["found"] == ["python", "redis"]
    assert row["missed"] == ["docker"]  # sqlite may be missing
    assert row["misjudged"] == {"redis": {"expected": "weak", "got": "supports"}}
    assert row["wrong"] == {"go": "weak"}
    assert row["forbidden_found"] == {"kafka": "weak"}


def test_a_broad_skill_without_a_label_is_listed_not_scored() -> None:
    row = score(small_case(), found(devops="weak", orm="supports"))
    assert row["wrong"] == {}
    assert row["not_scored"] == {"devops": "weak", "orm": "supports"}


def test_a_skill_that_may_be_found_must_not_be_supported() -> None:
    assert score(small_case(), found(sqlite="weak"))["misjudged"] == {}
    row = score(small_case(), found(sqlite="supports"))
    assert row["misjudged"] == {"sqlite": {"expected": "at_most_weak", "got": "supports"}}


def test_totals() -> None:
    row = score(small_case(), found(python="supports", redis="supports", kafka="supports"))
    t = totals([row])
    assert t["expected"] == 3 and t["recall"] == 0.667
    assert t["judgement_accuracy"] == 0.5
    assert t["should_support"] == 2 and t["supported"] == 1
    assert t["supported_wrongly"] == 2  # redis and kafka
    assert t["forbidden_found"] == 1 and t["wrong"] == 0


# --- the systems -------------------------------------------------------------------------------


def test_a_model_that_judges_like_the_rules_gives_the_rules_answer() -> None:
    case = CASES[0]
    skills, job = agents_skills(case, INDEX, QuotaWatch(RecordedLLM()))
    assert skills == rules_skills(case, INDEX)
    assert job.status == "succeeded" and job.llm_calls >= 1


def test_the_command_writes_both_files_with_before_and_after(tmp_path: Path) -> None:
    assert main(["--system", "rules", "--out", str(tmp_path)]) == 0
    report = json.loads((tmp_path / "code-reading-rules.json").read_text(encoding="utf-8"))
    assert report["after"]["supported"] > report["before"]["supported"]
    assert [r["id"] for r in report["cases"]] == [c.id for c in CASES]
    text = (tmp_path / "code-reading-rules.md").read_text(encoding="utf-8")
    assert "Without code" in text and "c01" in text


def test_the_held_out_repos_have_their_own_results_and_say_who_labelled_them(
    tmp_path: Path,
) -> None:
    assert main(["--system", "rules", "--held-out", "--out", str(tmp_path)]) == 0
    assert {p.name for p in tmp_path.iterdir()} == {
        "code-reading-heldout-rules.json",
        "code-reading-heldout-rules.md",
    }
    text = (tmp_path / "code-reading-heldout-rules.md").read_text(encoding="utf-8")
    assert "ch01" in text and "code_repos_heldout/README.md" in text


def test_the_agents_command_counts_calls(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("eval.run.make_provider", lambda only: RecordedLLM())
    args = ["--system", "agents", "--only", "gemini", "--cases", "c01,c04", "--out", str(tmp_path)]
    assert main(args) == 0
    report = json.loads((tmp_path / "code-reading-agents-subset.json").read_text(encoding="utf-8"))
    assert report["llm_calls"] == sum(report["answered_by"].values()) > 1


def test_a_used_up_quota_stops_the_run_and_writes_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr("eval.run.make_provider", lambda only: RecordedLLM(judging_fails=True))
    monkeypatch.setattr("eval.code_reading.RETRY", RetryPolicy(max_attempts=1))
    assert main(["--system", "agents", "--cases", "c01", "--out", str(tmp_path)]) == 2
    assert list(tmp_path.iterdir()) == []
    assert "rate limited" in capsys.readouterr().err


def test_a_case_that_failed_can_be_run_again(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A provider outage isn't bad reading: only a failed case is replaced, and it is said."""
    path = tmp_path / "code-reading-agents.json"
    run = ["--system", "agents", "--out", str(tmp_path)]
    monkeypatch.setattr("eval.run.make_provider", lambda only: RecordedLLM())
    assert main(run) == 0
    whole = json.loads(path.read_text(encoding="utf-8"))
    broken = json.loads(json.dumps(whole))
    [c01] = [r for r in broken["cases"] if r["id"] == "c01"]
    c01 |= {"ending": "failed", "found": [], "skills": {}}
    path.write_text(json.dumps(broken), encoding="utf-8")

    assert main([*run, "--again"]) == 0
    fixed = json.loads(path.read_text(encoding="utf-8"))
    assert fixed["run_again"] == ["c01"]
    assert fixed["cases"] == whole["cases"] and fixed["after"] == whole["after"]
    assert fixed["llm_calls"] == whole["llm_calls"] + 1
    assert "c01" in (tmp_path / "code-reading-agents.md").read_text(encoding="utf-8").split("|")[0]
