"""Tests for eval/scoring.py (M4.7): precision, recall, F1 for skills, accuracy for
status and confidence, and precision@k for the matching (M9.1), on hand-made answers."""

from eval.labels import ProfileLabels
from eval.scoring import SystemSkill, ranking_total, score_profile, score_ranking, total

LINK = {
    "source": "cv",
    "type": "cv_skills_list",
    "judgement": "supports",
    "reason_code": "named_in_list",
    "where": "Skills",
}


def labels(*skills: tuple[str, str, str]) -> ProfileLabels:
    return ProfileLabels.model_validate(
        {
            "profile_id": "p00",
            "labeled_by": "claude-code",
            "skills": [
                {"skill_id": s, "status": st, "confidence": c, "links": [LINK], "reason": "r"}
                for s, st, c in skills
            ],
        }
    )


def test_counts_found_missed_and_wrong_skills() -> None:
    answer = labels(
        ("python", "claimed", "medium"),
        ("sql", "claimed", "medium"),
        ("docker", "unverified", "low"),
    )
    output = [
        SystemSkill(skill_id="python", status="claimed", confidence="medium"),
        SystemSkill(skill_id="sql", status="demonstrated", confidence="high"),
        SystemSkill(skill_id="java", status="claimed", confidence="medium"),
    ]
    result = score_profile(answer, output)
    assert (result.found, result.wrong, result.missed) == (["python", "sql"], ["java"], ["docker"])
    assert result.precision == 2 / 3 and result.recall == 2 / 3
    assert result.f1 == 2 / 3
    assert result.status_accuracy == 1 / 2
    assert result.confidence_accuracy == 1 / 2


def test_inferred_only_skills_are_left_out_of_scoring() -> None:
    answer = labels(("python", "claimed", "medium"))
    output = [
        SystemSkill(skill_id="python", status="claimed", confidence="medium"),
        SystemSkill(
            skill_id="backend-development",
            status="unverified",
            confidence="low",
            inferred_only=True,
        ),
    ]
    result = score_profile(answer, output)
    assert result.wrong == [] and result.ignored == ["backend-development"]
    assert result.precision == 1.0


def test_empty_output_scores_zero_not_an_error() -> None:
    result = score_profile(labels(("python", "claimed", "medium")), [])
    assert (result.precision, result.recall, result.f1) == (0.0, 0.0, 0.0)
    assert result.status_accuracy is None


def test_total_adds_counts_before_dividing() -> None:
    a = score_profile(
        labels(("python", "claimed", "medium")),
        [SystemSkill(skill_id="python", status="claimed", confidence="medium")],
    )
    b = score_profile(
        labels(("sql", "claimed", "medium"), ("c", "claimed", "medium")),
        [SystemSkill(skill_id="java", status="claimed", confidence="medium")],
    )
    t = total([a, b])
    assert (t.tp, t.fp, t.fn) == (1, 1, 2)
    assert t.precision == 1 / 2 and t.recall == 1 / 3
    assert t.status_accuracy == 1.0


# --- matching (M9.1) ------------------------------------------------------------------------

RELEVANT = {"o1": True, "o2": False, "o3": True, "o4": False}


def test_precision_at_k_is_the_relevant_share_of_the_top_k() -> None:
    s = score_ranking("p00", ["o2", "o1", "o3"], ["strong", "strong", "partial"], RELEVANT)
    assert (s.precision_at_1, s.precision_at_2) == (0.0, 0.5)
    assert s.strong_precision == 0.5


def test_a_short_or_empty_ranking_counts_the_missing_places_as_misses() -> None:
    s = score_ranking("p00", ["o1"], ["weak"], RELEVANT)
    assert (s.precision_at_1, s.precision_at_2) == (1.0, 0.5)
    assert s.strong_precision is None
    empty = score_ranking("p00", [], [], RELEVANT)
    assert (empty.precision_at_1, empty.precision_at_2) == (0.0, 0.0)


def test_ranking_total_adds_counts_before_dividing() -> None:
    a = score_ranking("p00", ["o1", "o3"], ["strong", "partial"], RELEVANT)
    b = score_ranking("p01", ["o2", "o4"], ["strong", "strong"], RELEVANT)
    t = ranking_total([a, b])
    assert (t.precision_at_1, t.precision_at_2) == (0.5, 0.5)
    assert t.strong_precision == 1 / 3
