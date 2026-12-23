"""Tests for comparing the CV with the code (M18.5): every row of the table in
docs/design/evidence-model.md section 11, and what counts as "on the CV"; then when a
match rests on what the student describes only. Pure functions, no database."""

from typing import Any

import pytest

from app.db.values import EvidenceType, Judgement
from app.skills.code_check import code_check, is_self_described_only, self_described
from app.skills.status_rules import Link


def link(
    type_: EvidenceType, judgement: Judgement = "supports", reason: str = "", **location: Any
) -> Link:
    return Link(
        evidence_id="e",
        source_id="s",
        type=type_,
        judgement=judgement,
        reason_code=reason,
        location=location,
    )


CV = link("cv_skills_list", reason="named_in_list")
CODE = link("repo_code", reason="code_uses_skill")
SHARE = link("repo_language", reason="language_share_ok")
DEPENDENCY = link("repo_dependency", "weak", "dependency_only")
README = link("repo_readme", "weak", "readme_only")
FORK = link("repo_code", "weak", "forked_repo", is_fork=True)
NOT_AUTHOR = link("repo_code", "weak", "not_author", authored=False)
SMALL_SHARE = link("repo_language", "weak", "language_share_low")


@pytest.mark.parametrize(
    ("links", "category", "expected"),
    [
        ([CV, CODE], "framework", "backed_by_code"),
        ([CV, SHARE], "language", "backed_by_code"),
        ([CV, FORK, CODE], "framework", "backed_by_code"),
        ([CV, CODE], "practice", "backed_by_code"),  # code did show it
        ([CV, DEPENDENCY], "framework", "trace_only"),
        ([CV, README], "devops", "trace_only"),
        ([CV, NOT_AUTHOR], "framework", "trace_only"),
        ([CV, SMALL_SHARE], "language", "trace_only"),
        ([CV, FORK], "framework", "trace_only"),
        ([CV, FORK], "practice", "trace_only"),
        ([CV], "framework", "cv_only"),
        ([CV], None, "cv_only"),
        ([CODE], "framework", "code_only"),
        ([SHARE], "language", "code_only"),
        ([CV], "soft", "not_checkable"),
        ([CV], "spoken_language", "not_checkable"),
        ([CV], "practice", "not_checkable"),
        ([CV], "area", "not_checkable"),
        ([CV, README], "soft", "not_checkable"),  # a README isn't a code link
        ([FORK], "framework", None),
        ([DEPENDENCY], "framework", None),
        ([link("assessment", reason="assessment_confirmed")], "framework", None),
        ([link("manual_project", reason="concrete_work")], "framework", None),
        ([], "framework", None),
    ],
)
def test_each_row_of_the_table(links: list[Link], category: str | None, expected: str) -> None:
    assert code_check(links, category, repos_read=True) == expected
    assert code_check(links, category, repos_read=False) is None


@pytest.mark.parametrize(
    "on_cv",
    [
        link("cv_summary", reason="named_in_summary"),
        link("cv_project", reason="concrete_work"),
        link("cv_experience", "weak", "vague_mention", page=1),  # also a LinkedIn export
        link("certificate", reason="certificate_match", section="certificate", line=9),
    ],
)
def test_a_cv_or_linkedin_link_is_on_the_cv(on_cv: Link) -> None:
    assert code_check([on_cv, CODE], "framework", repos_read=True) == "backed_by_code"
    assert code_check([on_cv], "framework", repos_read=True) == "cv_only"


@pytest.mark.parametrize(
    "not_on_cv",
    [
        link("cv_education", "weak", "education_only"),
        link("cv_summary", "weak", "wants_to_learn"),
        link("cv_project", "weak", "inferred_from_related"),
        link("cv_experience", reason="concrete_work", typed=True),
        link("user_added", reason="added_by_user"),
        link("certificate", reason="certificate_match", field="title", link_status="none"),
        link("certificate", reason="certificate_link_checked", section="certificate"),
        link("assessment", reason="assessment_confirmed"),
    ],
)
def test_what_is_not_on_the_cv(not_on_cv: Link) -> None:
    assert code_check([not_on_cv, CODE], "framework", repos_read=True) == "code_only"
    assert code_check([not_on_cv], "framework", repos_read=True) is None


def test_an_inferred_repo_link_is_not_a_mention() -> None:
    inferred = link("repo_code", "weak", "inferred_from_related")
    assert code_check([CV, inferred], "framework", repos_read=True) == "cv_only"
    assert code_check([CV, inferred], "area", repos_read=True) == "not_checkable"


# --- a skill only the student describes (D-050, D-051) --------------------------------------

DESCRIBED = link("cv_project", reason="concrete_work")
TYPED_PROJECT = link("manual_project", reason="concrete_work")
TYPED_EXPERIENCE = link("cv_experience", reason="concrete_work", typed=True)
ADDED = link("user_added", reason="added_by_user")
SELF_TEST = link("self_test", reason="self_test_passed")


@pytest.mark.parametrize(
    ("links", "expected"),
    [
        ([DESCRIBED], True),
        ([DESCRIBED, CV], True),
        ([CV], True),  # the status decides the label, not this
        ([DESCRIBED, README, DEPENDENCY, FORK], True),  # weak links support nothing
        ([DESCRIBED, link("cv_education", "weak", "education_only")], True),
        ([DESCRIBED, CODE], False),
        ([DESCRIBED, SHARE], False),
        # what the student types counts like the CV (D-051)
        ([DESCRIBED, TYPED_PROJECT], True),
        ([DESCRIBED, TYPED_EXPERIENCE], True),
        ([DESCRIBED, ADDED], True),
        ([TYPED_PROJECT], True),
        ([TYPED_EXPERIENCE], True),
        ([ADDED], True),
        ([TYPED_PROJECT, TYPED_EXPERIENCE, ADDED, CODE], False),
        # so does the text of their own website (M18.12)
        ([link("portfolio_project", reason="concrete_work")], True),
        ([DESCRIBED, link("portfolio_project", reason="concrete_work")], True),
        ([link("portfolio_project", reason="concrete_work"), CODE], False),
        ([DESCRIBED, link("certificate", reason="certificate_match", field="title")], False),
        ([DESCRIBED, link("certificate", reason="certificate_link_checked", section="c")], False),
        ([DESCRIBED, SELF_TEST], False),
        ([DESCRIBED, link("assessment", reason="assessment_confirmed")], False),
        ([CODE], False),
        ([link("cv_project", "weak", "vague_mention")], False),  # nothing supports it
        ([link("manual_project", "weak", "vague_mention")], False),
        ([], False),
    ],
)
def test_supported_by_the_students_own_words_only(links: list[Link], expected: bool) -> None:
    assert self_described(links) is expected


# --- a match that rests on what the student describes only -----------------------------------


def asked(skill_id: str, group: str = "matched", **fields: Any) -> dict[str, Any]:
    return {"skill_id": skill_id, "importance": "required", "group": group, **fields}


NICE = {"importance": "nice_to_have"}
DESCRIBED_SKILLS = {"python", "docker", "git", "postgresql", "java", "teamwork", "databases"}
OR_PYTHON = [
    asked("java", "covered_by_alternative", alternative_id="python"),
    asked("python", **NICE),
]


@pytest.mark.parametrize(
    ("skills", "backed", "expected"),
    [
        ([asked("python"), asked("docker")], set(), True),
        ([asked("python"), asked("docker")], {"docker"}, False),
        ([asked("python"), asked("git", "missing")], {"git"}, True),
        ([asked("python"), asked("git", "to_strengthen")], {"git"}, True),
        ([asked("python"), asked("docker", **NICE)], {"docker"}, True),
        ([asked("python", "missing")], set(), False),  # nothing matched
        ([asked("python", **NICE)], set(), False),
        ([], set(), False),
        ([asked("teamwork"), asked("databases")], set(), False),  # code can't show them
        ([asked("teamwork"), asked("python")], set(), True),
        ([asked("teamwork"), asked("python")], {"teamwork"}, False),
        ([asked("perl")], set(), False),  # no evidence left since the match was saved
        # a narrower skill covers the one asked for
        ([asked("databases", via="postgresql")], set(), True),
        ([asked("databases", via="postgresql")], {"postgresql"}, False),
        ([asked("python", via="django")], {"python"}, False),
        # an alternative of the posting covers it
        (OR_PYTHON, set(), True),
        (OR_PYTHON, {"python"}, False),
    ],
)
def test_when_a_match_rests_on_the_students_words_only(
    skills: list[dict[str, Any]], backed: set[str], expected: bool
) -> None:
    result = is_self_described_only(
        skills,
        described=DESCRIBED_SKILLS,
        backed=backed,
        not_checkable={"teamwork", "databases"},
    )
    assert result is expected
