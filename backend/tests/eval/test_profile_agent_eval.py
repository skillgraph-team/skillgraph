"""Tests for the Profile Agent check (eval/profile_agent.py): the messy CVs are well formed,
and debatable skills count neither for nor against. No LLM."""

from app.skills.index import SkillIndex
from app.skills.taxonomy import read_taxonomy
from eval.profile_agent import cases, counts, verdict


def test_the_messy_cvs_use_known_skills_and_no_skill_is_both_expected_and_arguable() -> None:
    known = {s.id for s in read_taxonomy().skills}
    messy = cases("messy", SkillIndex.from_csv())
    assert len(messy) == 8
    for case in messy:
        assert {*case["expected"], *case["arguable"]} <= known, case["id"]
        assert not set(case["expected"]) & set(case["arguable"]), case["id"]


def test_arguable_skills_count_neither_for_nor_against() -> None:
    case = {"expected": ["python", "git"], "arguable": ["teamwork"]}
    assert counts(case, {"python", "teamwork", "rust"}) == {"right": 1, "wrong": 1, "missed": 1}
    assert [verdict(case, s) for s in ("python", "teamwork", "rust")] == [
        "right",
        "arguable",
        "wrong",
    ]
