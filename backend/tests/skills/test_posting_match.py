"""Tests for the rule-based matcher (M7.3, System A), on made-up profile × posting pairs.

- Lists: a claimed or better skill with medium/high confidence is matched; unverified or
  low confidence is "to strengthen"; absent is missing (evidence model §9.8).
- A narrower skill covers a broader requirement (PostgreSQL → Databases), with `via`.
- Score: weighted average of status × confidence, nice-to-have counting half.
- Category: strong only when every required skill is matched and the score is high;
  partial in the middle; weak at the bottom. Without any required skill, never strong.
- The explanation is codes plus data only, never sentences.
- On the labeled pairs, the evaluation writes precision for the baseline.
"""

import json
from pathlib import Path

from app.opportunities.requirements import (
    ExperienceRequirement,
    PostingRequirements,
    SkillRequirement,
)
from app.skills.posting_match import ProfileSkill, match_posting, parents_of
from app.skills.status_rules import Link, compute
from eval.match import main


def skill(skill_id: str, status: str = "demonstrated", confidence: str = "high") -> ProfileSkill:
    return ProfileSkill(skill_id=skill_id, status=status, confidence=confidence)  # type: ignore[arg-type]


def posting(required: list[str], nice: list[str] | None = None) -> PostingRequirements:
    skills = [SkillRequirement(skill_id=s, importance="required", raw_text=s) for s in required]
    skills += [
        SkillRequirement(skill_id=s, importance="nice_to_have", raw_text=s) for s in nice or []
    ]
    return PostingRequirements(skills=skills, experience=[], qualifications=[])


def test_every_required_skill_demonstrated_is_a_strong_match() -> None:
    result = match_posting([skill("python"), skill("sql")], posting(["python", "sql"]))
    assert (result.category, result.score) == ("strong", 1.0)
    assert [m.skill_id for m in result.details.matched] == ["python", "sql"]


def test_a_missing_required_skill_is_never_strong() -> None:
    profile = [skill("python"), skill("sql"), skill("git")]
    result = match_posting(profile, posting(["python", "sql", "git", "kubernetes"]))
    assert result.score == 0.75 and result.category == "partial"
    assert [m.skill_id for m in result.details.missing] == ["kubernetes"]


def test_unverified_or_low_confidence_is_to_strengthen_not_matched() -> None:
    profile = [skill("python"), skill("sql", "claimed", "low"), skill("git", "unverified", "low")]
    result = match_posting(profile, posting(["python", "sql", "git"]))
    assert [m.skill_id for m in result.details.to_strengthen] == ["sql", "git"]
    assert result.category != "strong"


def test_a_claim_counts_less_than_demonstrated_work() -> None:
    claimed = match_posting([skill("python", "claimed", "medium")], posting(["python"]))
    assert claimed.score == 0.63  # 0.7 × 0.9
    assert claimed.category == "partial"  # matched, but the score stays under 0.7


def test_nice_to_have_skills_weigh_half() -> None:
    result = match_posting([skill("python")], posting(["python"], nice=["docker", "aws"]))
    assert result.score == 0.5  # (1 + 0.5×0 + 0.5×0) / 2
    assert result.category == "partial"  # every required is there, but the score is 0.5


def test_a_posting_that_lists_no_required_skill_is_never_strong() -> None:
    """ "0 of 0" isn't a strong match: nothing says what the job needs."""
    result = match_posting([skill("python"), skill("docker")], posting([], ["python", "docker"]))
    assert (result.category, result.score) == ("partial", 1.0)
    assert result.details.explanation[0].code == "summary_no_required"
    assert match_posting([skill("git")], posting([], ["python"])).category == "weak"


def test_a_narrower_skill_covers_a_broader_requirement() -> None:
    parents = parents_of([("postgresql", "sql"), ("sql", "databases")])
    result = match_posting([skill("postgresql")], posting(["databases"]), parents=parents)
    [matched] = result.details.matched
    assert (matched.skill_id, matched.via) == ("databases", "postgresql")
    # but not the other way round: "Databases" doesn't show PostgreSQL
    reverse = match_posting([skill("databases")], posting(["postgresql"]), parents=parents)
    assert [m.skill_id for m in reverse.details.missing] == ["postgresql"]


def test_an_empty_profile_is_weak_and_a_posting_without_skills_scores_zero() -> None:
    assert match_posting([], posting(["python"])).category == "weak"
    empty = match_posting([skill("python")], posting([]))
    assert (empty.score, empty.category) == (0.0, "weak")


def test_the_explanation_is_codes_and_data() -> None:
    requirements = posting(["python", "kubernetes"], nice=["docker"])
    requirements.experience.append(
        ExperienceRequirement(importance="required", raw_text="0 to 2 years", min_years=0)
    )
    result = match_posting([skill("python"), skill("docker", "claimed", "high")], requirements)
    items = {item.code: item.data for item in result.details.explanation}
    assert items["summary_partial"] == {
        "required_matched": 1,
        "required_total": 2,
        "nice_matched": 1,
        "nice_total": 1,
    }
    assert items["required_missing"] == {"skill_ids": ["kubernetes"]}
    assert items["required_matched"] == {"skill_ids": ["python"]}
    assert items["nice_matched"] == {"skill_ids": ["docker"]}
    assert items["experience_asked"] == {"min_years": 0, "raw_text": "0 to 2 years"}
    for item in result.details.explanation:
        assert item.code.isidentifier() and item.code.islower()


def test_the_evaluation_records_precision_on_the_labeled_pairs(tmp_path: Path) -> None:
    assert main(["--system", "baseline", "--out", str(tmp_path)]) == 0
    data = json.loads((tmp_path / "matching-baseline.json").read_text(encoding="utf-8"))
    assert data["pairs"] >= 50
    strong = data["strong_is_relevant"]
    assert strong["tp"] + strong["fp"] + strong["fn"] + strong["tn"] == data["pairs"]
    assert strong["precision"] is not None and 0 <= strong["precision"] <= 1
    assert "| Precision |" in (tmp_path / "matching-baseline.md").read_text(encoding="utf-8")


# --- self-tests and assessed (M11.10, D-040) ---------------------------------------------


def test_a_self_tested_skill_counts_as_a_claim_not_as_work() -> None:
    """A passed self-test alone gives claimed · medium (status rules), so the matcher
    treats it like a skill named on the CV: matched, worth less than demonstrated."""
    passed = Link(
        evidence_id="st-1",
        source_id="self-test-python",
        type="self_test",
        judgement="supports",
        reason_code="self_test_passed",
    )
    rules = compute([passed])
    self_tested = skill("python", rules.status, rules.confidence)

    by_test = match_posting([self_tested], posting(["python"]))
    by_cv = match_posting([skill("python", "claimed", "medium")], posting(["python"]))
    by_work = match_posting([skill("python")], posting(["python"]))

    assert [m.skill_id for m in by_test.details.matched] == ["python"]
    assert by_test.score == by_cv.score
    assert by_test.score < by_work.score


def test_assessed_is_the_strongest_status() -> None:
    assessed = match_posting([skill("python", "assessed", "high")], posting(["python"]))
    demonstrated = match_posting([skill("python")], posting(["python"]))
    assert (assessed.category, assessed.score) == ("strong", 1.0)
    assert assessed.score >= demonstrated.score
