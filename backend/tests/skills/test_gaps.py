"""Tests for the gap analysis (M8.1): a match's skills split into missing, weak and
satisfied, most important first. Offline, no database.

The example pairs are labeled evaluation pairs from docs/design/match-explanations.md §6,
matched by the rules on the real test profiles (as in tests/agents/test_match_examples.py).
- p08 × o11 (Flutter profile, iOS posting): SwiftUI and iOS missing, Swift only a hint.
- p01 × o01 (strong): every required skill satisfied; only nice-to-haves are gaps.
- p17 × o31 (Java profile, Python posting): the required Python skills come first.
Small made-up matches check the order rules one by one.
"""

from typing import Any

from app.agents.matching import FinalSkill, rules_result
from app.skills.gaps import GapAnalysis, analyse_gaps
from app.skills.posting_finder import find_requirements
from app.skills.posting_match import ProfileSkill, match_posting
from eval.match import match_skills
from tests.agents.test_match_examples import _data, context_for


def rules_gaps(profile_id: str, posting_id: str) -> GapAnalysis:
    """The gap analysis of the rules' match of a labeled pair."""
    index, parents, _, profiles, postings = _data()
    skills = match_skills(profiles[profile_id], index)
    requirements = find_requirements(postings[posting_id].description, index)
    rules = match_posting(
        [ProfileSkill(skill_id=s.skill_id, status=s.status, confidence=s.confidence)
         for s in skills],
        requirements,
        parents=parents,
    )  # fmt: skip
    context, _ = context_for(profile_id, posting_id)
    result = rules_result(rules, context)
    final = [FinalSkill.model_validate(s) for s in result["skills"]]  # type: ignore[union-attr]
    return analyse_gaps(final, raw_text={r.skill_id: r.raw_text for r in requirements.skills})


def ids(items: list[Any]) -> list[str]:
    return [i.skill_id for i in items]


# --- the example profiles ------------------------------------------------------------------


def test_near_miss_lists_the_ios_skills_as_gaps_required_first() -> None:
    analysis = rules_gaps("p08", "o11")

    # The posting has "- Xcode." as a requirement; the skill is on the list since M22.1.
    assert ids(analysis.missing) == ["ios", "swiftui", "xcode", "unit-testing", "accessibility"]
    assert ids(analysis.weak) == ["swift"]
    swift = analysis.weak[0]
    assert (swift.status, swift.confidence) == ("unverified", "low")
    assert swift.evidence_id is not None  # the 0.6 % of Swift it rests on
    assert "git" in ids(analysis.satisfied)
    # required gaps (missing, then weak) before nice-to-have ones
    assert ids(analysis.gaps()) == [
        "ios",
        "swiftui",
        "xcode",
        "swift",
        "unit-testing",
        "accessibility",
    ]
    assert [g.priority for g in analysis.gaps()] == [1, 2, 3, 4, 5, 6]
    assert analysis.missing[0].raw_text == "Swift and SwiftUI, with at least one iOS app you built."


def test_a_strong_match_has_only_nice_to_have_gaps() -> None:
    analysis = rules_gaps("p01", "o01")
    assert all(g.importance == "nice_to_have" for g in analysis.gaps())
    assert ids(analysis.missing) == ["code-review", "cloud-computing", "aws"]
    assert {"python", "sql", "databases", "git", "api-design"} <= set(ids(analysis.satisfied))
    assert analysis.required_gaps() == []


def test_a_poor_match_puts_the_missing_required_skills_first() -> None:
    analysis = rules_gaps("p17", "o31")
    required = analysis.required_gaps()
    assert ids(required) == ["python", "django", "flask", "fastapi"]  # the posting's order
    assert all(g.kind == "missing" for g in required)
    assert ids(analysis.gaps())[: len(required)] == ids(required)


# --- the order rules -----------------------------------------------------------------------


def skill(skill_id: str, group: str, importance: str = "required", **more: Any) -> FinalSkill:
    return FinalSkill.model_validate(
        {"skill_id": skill_id, "group": group, "importance": importance} | more
    )


def test_weak_skills_are_ordered_weakest_first() -> None:
    analysis = analyse_gaps(
        [
            skill("a", "to_strengthen", status="claimed", confidence="low"),
            skill("b", "to_strengthen", status="unverified", confidence="low"),
            skill("c", "to_strengthen", status="unverified", confidence="medium"),
        ]
    )
    assert ids(analysis.weak) == ["b", "c", "a"]


def test_an_alternative_satisfies_the_requirement() -> None:
    analysis = analyse_gaps(
        [
            skill("laravel", "matched", status="demonstrated", confidence="high"),
            skill("symfony", "covered_by_alternative", alternative_id="laravel"),
        ]
    )
    assert analysis.gaps() == []
    symfony = next(s for s in analysis.satisfied if s.skill_id == "symfony")
    assert symfony.alternative_id == "laravel"


def test_required_comes_before_nice_to_have_in_every_list() -> None:
    analysis = analyse_gaps(
        [
            skill("n1", "missing", "nice_to_have"),
            skill("r1", "missing"),
            skill("n2", "matched", "nice_to_have", status="claimed", confidence="medium"),
            skill("r2", "matched", status="claimed", confidence="medium"),
        ]
    )
    assert ids(analysis.missing) == ["r1", "n1"]
    assert ids(analysis.satisfied) == ["r2", "n2"]


def test_no_requirements_means_no_gaps() -> None:
    assert analyse_gaps([]) == GapAnalysis(missing=[], weak=[], satisfied=[])
