"""Tests for a language only other people wrote in the student's own repo (M18.9)."""

from typing import Any

import pytest

from app.ingestion.github_repos import CodeFile, RepoInfo
from app.skills.index import SkillIndex
from app.skills.judge import judge
from app.skills.repo_finder import find_in_repo
from tests.skills.test_repo_finder import TODAY, make_repo

NOTEBOOK = "Jupyter Notebook"


@pytest.fixture(scope="module")
def index() -> SkillIndex:
    return SkillIndex.from_csv()


def file(path: str, language: str | None, authored: bool | None) -> CodeFile:
    return CodeFile(path=path, content="x = 1\n", language=language, authored=authored)


def shared(language: str, *files: CodeFile, **facts: Any) -> RepoInfo:
    values: dict[str, Any] = {"unread_languages": [], **facts}
    return make_repo(language_shares={language: 60.0}, code_files=list(files), **values)


def reason(repo: RepoInfo, index: SkillIndex) -> str:
    found = find_in_repo(repo, index, github_username="sam", today=TODAY)
    [language] = [f for f in found if f.type == "repo_language"]
    return judge("repo_language", language.quote, language.location).reason_code


@pytest.mark.parametrize(
    ("language", "path", "file_language"),
    [
        ("Ruby", "lib/seed.rb", "Ruby"),
        ("Shell", "bin/run.sh", "Shell"),
        ("HCL", "infra/network.tf", None),  # the import gives configuration files no language
        ("Dockerfile", "Dockerfile", None),
        (NOTEBOOK, "study.ipynb", "Python"),  # a notebook's file has the language inside
    ],
)
def test_a_language_only_others_wrote_is_not_the_students(
    language: str, path: str, file_language: str | None, index: SkillIndex
) -> None:
    theirs = file(path, file_language, False)
    assert reason(shared(language, theirs), index) == "not_author"


@pytest.mark.parametrize("authored", [True, None])
def test_one_file_that_may_be_the_students_is_enough(
    authored: bool | None, index: SkillIndex
) -> None:
    files = [file("lib/a.rb", "Ruby", False), file("lib/b.rb", "Ruby", authored)]
    assert reason(shared("Ruby", *files), index) == "language_share_ok"


def test_a_notebook_of_the_students_counts_for_its_language(index: SkillIndex) -> None:
    files = [file("a.py", "Python", False), file("b.ipynb", "Python", True)]
    assert reason(shared("Python", *files), index) == "language_share_ok"


def test_without_files_of_the_language_nothing_changes(index: SkillIndex) -> None:
    assert reason(shared("Ruby", file("a.py", "Python", False)), index) == "language_share_ok"


@pytest.mark.parametrize("unread", [["Ruby"], [NOTEBOOK], None])
def test_files_nobody_checked_leave_the_language_as_it_was(
    unread: list[str] | None, index: SkillIndex
) -> None:
    """Unread files of the language, a notebook that could hold any language, or an import
    from before this was recorded: the student may have written those."""
    repo = shared("Ruby", file("lib/a.rb", "Ruby", False), unread_languages=unread)
    assert reason(repo, index) == "language_share_ok"


def test_unread_files_of_another_language_do_not_matter(index: SkillIndex) -> None:
    repo = shared("Ruby", file("lib/a.rb", "Ruby", False), unread_languages=["CSS"])
    assert reason(repo, index) == "not_author"
