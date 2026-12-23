"""Who decides each piece of evidence (M18.8, D-049): the fixed rules or the Evidence Agent."""

from typing import Any, get_args

import pytest

from app.agents.evidence import EvidenceItem, rules_only
from app.db.values import EvidenceType
from app.skills.judge import judge
from app.skills.who_decides import DECIDED_BY_RULES, clear_code, rules_decide

MINE = {"owned": True, "is_fork": False, "authored": True}
CLEAR = {**MINE, "uses": 4, "code_lines": 40}


def test_every_evidence_type_says_who_decides_it() -> None:
    """A new type (another field's) can't be added without choosing."""
    assert set(DECIDED_BY_RULES) == set(get_args(EvidenceType))


@pytest.mark.parametrize(
    "type_",
    ["cv_education", "repo_dependency", "repo_readme", "repo_language", "user_added", "self_test"],
)
def test_facts_are_decided_by_the_rules(type_: EvidenceType) -> None:
    assert rules_decide(type_, {})


@pytest.mark.parametrize(
    "type_",
    [
        "cv_skills_list",
        "cv_summary",
        "cv_experience",
        "cv_project",
        "manual_project",
        "portfolio_project",
    ],
)
def test_sentences_are_read_by_the_agent(type_: EvidenceType) -> None:
    assert not rules_decide(type_, {})


@pytest.mark.parametrize(
    ("status", "by_rules"),
    [("checked", True), ("mismatch", True), ("unchecked", False), ("none", False), (None, False)],
)
def test_a_certificate_is_a_fact_once_its_link_was_checked(
    status: str | None, by_rules: bool
) -> None:
    assert rules_decide("certificate", {"link_status": status}) is by_rules


@pytest.mark.parametrize(
    "facts",
    [
        {"is_fork": True},
        {"authored": False},
        {"authored": None, "owned": False},
        {"uses": 0},
        {"code_lines": 4},
        {"own_lines": 0},
    ],
)
def test_code_that_fails_a_fact_is_decided_and_weak(facts: dict[str, Any]) -> None:
    location = {**CLEAR, **facts}
    assert rules_decide("repo_code", location)
    assert judge("repo_code", "x()", location).judgement == "weak"


@pytest.mark.parametrize(
    "facts", [{}, {"uses": 2}, {"code_lines": 10}, {"owned": False}, {"authored": None}]
)
def test_code_that_clearly_uses_the_skill_is_decided_and_supports(facts: dict[str, Any]) -> None:
    location = {**CLEAR, **facts}
    assert clear_code(location) and rules_decide("repo_code", location)
    assert judge("repo_code", "x()", location).judgement == "supports"


def test_a_configuration_file_has_no_line_count_and_can_be_clear() -> None:
    assert rules_decide("repo_code", {**MINE, "uses": 3})


@pytest.mark.parametrize("facts", [{"uses": 1}, {"code_lines": 9}, {"own_lines": 3}])
def test_doubtful_code_is_read_by_the_agent(facts: dict[str, Any]) -> None:
    """One use, few lines, or a starter file with a few lines of the person's own."""
    assert not rules_decide("repo_code", {**CLEAR, **facts})


def test_code_whose_uses_were_not_counted_is_doubtful() -> None:
    assert not rules_decide("repo_code", MINE)


@pytest.mark.parametrize("type_", get_args(EvidenceType))
@pytest.mark.parametrize("link_status", [None, "checked", "mismatch", "unchecked"])
def test_what_no_agent_may_ever_judge_is_always_decided_by_the_rules(
    type_: EvidenceType, link_status: str | None
) -> None:
    """`rules_only` (also used by matching) is the narrower of the two checks."""
    location = {"link_status": link_status}
    item = EvidenceItem(
        evidence_id="e1", source_id=None, type=type_, quote="q", language="en", location=location
    )
    if rules_only(item):
        assert rules_decide(type_, location)


@pytest.mark.parametrize(("lines", "by_rules"), [(1, False), (9, False), (10, True)])
def test_a_short_configuration_file_is_read_by_the_agent(lines: int, by_rules: bool) -> None:
    """M18.9: never refused by the rules for being short, only not clear."""
    location = {**MINE, "uses": 3, "config_lines": lines}
    assert rules_decide("repo_code", location) is by_rules
    assert judge("repo_code", "RUN make", location).judgement == "supports"
