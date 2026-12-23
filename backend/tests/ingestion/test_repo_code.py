"""Tests for reading a repo's code files, who wrote them and the AI credit (M18.2),
and for the number of requests an import costs."""

import json
from pathlib import Path
from typing import Any

import pytest

from app.ingestion.github_client import RAW_MAX_BYTES, GitHubUnavailableError
from app.ingestion.github_repos import (
    MAX_CODE_CHARS,
    REPO_REQUESTS,
    AiCredit,
    Commits,
    NoCommitsInRepoError,
    RepoInfo,
    RepoIsForkError,
    RepoNotFoundError,
    cut_at_a_line,
    fetch_repo,
    fetch_repos,
    readme_path,
)
from tests.fixtures.github.fake_github import FakeGitHub, team_repo

ME = {"login": "Test-Student", "type": "User", "contributions": 5}
MATE = {"login": "a-classmate", "type": "User", "contributions": 5}
BOTS = [
    {"login": "dependabot[bot]", "type": "Bot", "contributions": 9},
    {"login": "renovate[bot]", "type": "User", "contributions": 9},
]
NOBODY = {"type": "Anonymous", "name": "Sam", "email": "sam@pc.local", "contributions": 5}
"""Commits linked to no account: a teammate's, or the student's own from another computer."""
CODE = "def total(prices):\n    return sum(prices)\n" * 5


class Account(FakeGitHub):
    """test-student with `count` repos of the same files. Commit searches find something
    in every file but `web.py`."""

    def __init__(self, contributors: Any, *, count: int = 1, files: int = 3) -> None:
        super().__init__()
        self.count = count
        paths = ["web.py", *(f"part{n}/mod.py" for n in range(files - 1))]
        listing = self.responses["/users/test-student/repos?per_page=20&sort=pushed&type=owner"]
        repos = [
            {**listing["body"][0], "name": f"r{n}", "full_name": f"test-student/r{n}"}
            for n in range(count)
        ]
        self.answer(f"/users/test-student/repos?per_page={count}&sort=pushed&type=owner", repos)
        for n in range(count):
            repo = f"/repos/test-student/r{n}"
            self.answer(f"{repo}/languages", {"Python": 100})
            self.answer(f"{repo}/contributors?anon=1&per_page=100", contributors)
            entries = [{"path": p, "type": "blob", "size": 500} for p in ["README.md", *paths]]
            self.answer(f"{repo}/git/trees/main?recursive=1", {"tree": entries})
            self.answer(
                f"{repo}/commits?author=test-student&per_page=100",
                [{"commit": {"message": "Secret plan\n\nMade-with: Cursor"}}],
            )
            self.answer(f"raw:/test-student/r{n}/main/README.md", "# Hello")
            for path in paths:
                self.answer(f"raw:/test-student/r{n}/main/{path}", CODE)
                key = f"{repo}/commits?author=test-student&path={path.replace('/', '%2F')}"
                self.answer(f"{key}&per_page=1", [] if path == "web.py" else [{"sha": "1"}])

    def fetch(self, tmp_path: Path, token: str | None = None) -> list[RepoInfo]:
        client = self.client(tmp_path, token=token)
        return fetch_repos(client, "test-student", max_repos=self.count)

    @property
    def checks(self) -> list[str]:
        return [key for key in self.requests if "&path=" in key]


def authored(repo: RepoInfo) -> dict[str, bool | None]:
    return {file.path: file.authored for file in repo.code_files}


@pytest.mark.parametrize(
    ("contributors", "expected"),
    [([ME], True), ([ME, *BOTS], True), ([], None), (BOTS, None), ([MATE], False)]
    + [([NOBODY], None), ([ME, {**NOBODY, "name": "dependabot[bot]"}], True)],
)
def test_authorship_known_without_asking(
    tmp_path: Path, contributors: Any, expected: bool | None
) -> None:
    fake = Account(contributors)
    [repo] = fake.fetch(tmp_path)

    assert list(authored(repo).values()) == [expected] * 3
    assert fake.checks == []


def test_shared_repo_asks_file_by_file(tmp_path: Path) -> None:
    [repo] = Account([ME, MATE]).fetch(tmp_path)

    assert authored(repo) == {"web.py": False, "part0/mod.py": True, "part1/mod.py": True}


def test_commits_linked_to_no_account_make_a_repo_shared(tmp_path: Path) -> None:
    """The files with a linked commit still count, so a student's own unlinked commits
    don't cost them the repo."""
    [repo] = Account([ME, NOBODY]).fetch(tmp_path)

    assert authored(repo) == {"web.py": False, "part0/mod.py": True, "part1/mod.py": True}
    assert repo.commits == Commits(by_user=5, total=10)


def test_unknown_or_cut_contributor_list_asks_too(tmp_path: Path) -> None:
    for number, people in enumerate((None, [MATE] * 100)):
        fake = Account(people)
        if people is None:
            fake.override("/repos/test-student/r0/contributors?anon=1&per_page=100", 204)
        [repo] = fake.fetch(tmp_path / str(number))
        assert authored(repo)["web.py"] is False and len(fake.checks) == 3


def test_ten_shared_repos_stay_within_sixty_requests(tmp_path: Path) -> None:
    fake = Account([ME, MATE], count=10, files=20)
    repos = fake.fetch(tmp_path)

    assert len(fake.api_requests) == 59
    # What we couldn't check is dropped: None would count as the owner's own work.
    assert [len(repo.code_files) for repo in repos] == [6, 4, 1, 1, 1, 1, 1, 1, 1, 1]
    assert all(value is not None for repo in repos for value in authored(repo).values())


def test_with_a_token_every_file_is_checked(tmp_path: Path) -> None:
    fake = Account([ME, MATE], count=3, files=20)
    repos = fake.fetch(tmp_path, token="ghp_secret_test_token")

    assert [len(repo.code_files) for repo in repos] == [12, 12, 12]
    for key, headers in zip(fake.requests, fake.seen_headers, strict=True):
        assert ("authorization" in headers) is not key.startswith("raw:")


def test_a_commit_search_github_cannot_answer_does_not_stop_the_import(tmp_path: Path) -> None:
    """GitHub answers 500 for the history of one file of linux."""
    fake = Account([ME, MATE])
    for key in fake.responses:
        if "/r0/commits" in key:
            fake.override(key, 500)
    [repo] = fake.fetch(tmp_path)

    assert repo.readme is not None and repo.code_files == [] and repo.ai_credit is None
    assert len(fake.checks) == 1


def test_ai_credit_keeps_counts_and_names_only(tmp_path: Path) -> None:
    [repo] = Account([ME]).fetch(tmp_path)

    assert repo.ai_credit == AiCredit(commits_checked=1, commits_credited=1, tools=["Cursor"])
    assert "Secret plan" not in repo.model_dump_json()


def test_no_ai_credit_without_commits(tmp_path: Path) -> None:
    fake = Account([MATE])
    [repo] = fake.fetch(tmp_path)

    assert repo.ai_credit is None
    assert not [key for key in fake.requests if "/commits" in key]


def test_a_file_that_fails_or_is_gone_is_left_out(tmp_path: Path) -> None:
    fake = Account([ME])
    fake.override("raw:/test-student/r0/main/web.py", 503)
    fake.override("raw:/test-student/r0/main/part0/mod.py", 404)
    [repo] = fake.fetch(tmp_path)

    assert list(authored(repo)) == ["part1/mod.py"]


def test_file_host_down_stops_the_import(tmp_path: Path) -> None:
    fake = Account([ME], files=6)
    for key in fake.responses:
        if key.startswith("raw:"):
            fake.override(key, 503)

    with pytest.raises(GitHubUnavailableError):
        fake.fetch(tmp_path)
    assert len([key for key in fake.requests if key.startswith("raw:")]) == 3


def test_long_generated_and_nul_files(tmp_path: Path) -> None:
    fake = Account([ME])
    fake.answer("raw:/test-student/r0/main/web.py", "x = 1  # line\n" * 3_000)
    fake.answer("raw:/test-student/r0/main/part0/mod.py", "a\x00 = 1\nb = 2\n")
    fake.answer("raw:/test-student/r0/main/part1/mod.py", "# Generated by a tool\nx = 1\n")
    [repo] = fake.fetch(tmp_path)
    files = {file.path: file for file in repo.code_files}

    assert set(files) == {"web.py", "part0/mod.py"}
    assert files["web.py"].truncated and files["web.py"].content.endswith("line\n")
    assert len(files["web.py"].content) <= MAX_CODE_CHARS
    assert files["part0/mod.py"].content == "a = 1\nb = 2\n"


def test_notebooks_give_their_code_only(tmp_path: Path) -> None:
    fake = Account([ME])
    notebook = {
        "metadata": {"kernelspec": {"name": "python3"}},
        "cells": [{"cell_type": "code", "source": "import pandas\n", "outputs": ["private"]}],
    }
    names = ["good.ipynb", "cut.ipynb", "broken.ipynb"]
    entries = [{"path": name, "type": "blob", "size": 900} for name in names]
    fake.answer("/repos/test-student/r0/git/trees/main?recursive=1", {"tree": entries})
    raw = "raw:/test-student/r0/main"
    fake.answer(f"{raw}/good.ipynb", json.dumps(notebook))
    fake.answer(f"{raw}/cut.ipynb", json.dumps(notebook) + " " * RAW_MAX_BYTES)
    fake.answer(f"{raw}/broken.ipynb", json.dumps(notebook)[:-9])
    [repo] = fake.fetch(tmp_path)

    [file] = repo.code_files
    assert (file.path, file.language, file.content) == ("good.ipynb", "Python", "import pandas\n")


def team(tmp_path: Path, fake: FakeGitHub, name: str = "team/shop") -> RepoInfo:
    return fetch_repo(fake.client(tmp_path), "Test-Student", name)


def test_one_team_repo_by_name(tmp_path: Path) -> None:
    fake = FakeGitHub()
    fake.add_team_repo()
    repo = team(tmp_path, fake)

    assert repo.added_by_user and repo.owner == "team"
    assert authored(repo) == {"api/routes.py": True, "web/App.tsx": False}
    assert repo.commits == Commits(by_user=10, total=40)  # not the bot's
    assert repo.ai_credit is not None and repo.ai_credit.tools == ["Cursor"]
    assert len(fake.api_requests) == 7 <= REPO_REQUESTS


def test_renamed_repo_comes_back_under_its_new_name(tmp_path: Path) -> None:
    fake = FakeGitHub()
    fake.add_team_repo()
    location = {"Location": "https://api.github.com/repositories/7"}
    fake.override("/repos/team/old-shop", 301, location)
    fake.answer("/repositories/7", team_repo("team/shop"))

    assert team(tmp_path, fake, "team/old-shop").full_name == "team/shop"


@pytest.mark.parametrize(
    ("changes", "error"),
    [({"fork": True}, RepoIsForkError), ({"private": True}, RepoNotFoundError)],
)
def test_forks_and_private_repos_are_refused(
    tmp_path: Path, changes: dict[str, Any], error: type[Exception]
) -> None:
    fake = FakeGitHub()
    fake.answer("/repos/team/shop", team_repo("team/shop", **changes))

    with pytest.raises(error):
        team(tmp_path, fake)
    assert fake.requests == ["/repos/team/shop"]


@pytest.mark.parametrize(
    ("status", "error"),
    [
        (409, NoCommitsInRepoError),  # an empty repo
        (200, NoCommitsInRepoError),
        (500, GitHubUnavailableError),
    ],
)
def test_no_commits_by_the_user(tmp_path: Path, status: int, error: type[Exception]) -> None:
    fake = FakeGitHub()
    fake.add_team_repo()
    search = "/repos/team/shop/commits?author=test-student&per_page=100"
    if status == 200:
        fake.answer(search, [])
    else:
        fake.override(search, status)

    with pytest.raises(error):
        team(tmp_path, fake)


def test_unknown_repo(tmp_path: Path) -> None:
    fake = FakeGitHub()
    fake.override("/repos/team/shop", 404)

    with pytest.raises(RepoNotFoundError):
        team(tmp_path, fake)


@pytest.mark.parametrize("name", ["team/shop", "team/old-shop"])
def test_a_refused_repo_can_be_tried_again_at_once(tmp_path: Path, name: str) -> None:
    """The student makes it public, or links their commit email, and retries: the cache
    must not repeat the old answer for an hour."""
    fake = FakeGitHub()
    fake.add_team_repo()
    location = {"Location": "https://api.github.com/repos/team/shop"}
    fake.override("/repos/team/old-shop", 301, location)
    search = "/repos/team/shop/commits?author=test-student&per_page=100"
    found, linked = dict(fake.responses["/repos/team/shop"]), dict(fake.responses[search])

    fake.override("/repos/team/shop", 404)
    with pytest.raises(RepoNotFoundError):
        team(tmp_path, fake, name)
    fake.responses["/repos/team/shop"] = found
    fake.answer(search, [])
    with pytest.raises(NoCommitsInRepoError):
        team(tmp_path, fake, name)
    fake.responses[search] = linked
    assert team(tmp_path, fake, name).full_name == "team/shop"


@pytest.mark.parametrize("people", [[MATE] * 100, [MATE], []])
def test_user_missing_from_the_contributor_list(tmp_path: Path, people: Any) -> None:
    """Over 100 people, or a list some hours old: the commit search is what counts."""
    fake = FakeGitHub()
    fake.add_team_repo()
    fake.answer("/repos/team/shop/contributors?anon=1&per_page=100", people)
    repo = team(tmp_path, fake)

    assert authored(repo) == {"api/routes.py": True, "web/App.tsx": False}
    total = 5 * len(people)
    assert repo.commits == Commits(by_user=1 if people else 0, total=total + (1 if people else 0))


def test_cut_at_a_line() -> None:
    assert cut_at_a_line("ab\ncd\nef", 7) == "ab\ncd\n"
    assert cut_at_a_line("abcdef", 3) == "abc"
    assert cut_at_a_line("ab\n", 3) == "ab\n"


def test_readme_path_prefers_what_github_shows() -> None:
    def pick(*paths: str) -> str | None:
        return readme_path([{"path": path, "type": "blob"} for path in paths])

    assert pick("docs/README.md", "README.fr.md", "Readme.md", "src/README.md") == "Readme.md"
    assert pick("README.md", ".github/README.md") == ".github/README.md"
    assert pick("docs/readme.rst") == "docs/readme.rst"
    assert pick("readme.py", "src/README.md") is None


@pytest.mark.parametrize(
    ("contributors", "files", "token", "unread"),
    [
        ([ME, MATE], 3, None, []),  # all three were checked
        ([ME, MATE], 9, None, ["Python"]),  # more than the 6 checks
        ([ME, MATE], 9, "ghp_secret_test_token", []),
        ([ME, MATE], 20, "ghp_secret_test_token", ["Python"]),  # more than the 12 files
        ([MATE], 20, None, []),  # no commit of the student: every file is someone else's
        ([ME, MATE, NOBODY], 3, None, ["Python"]),  # the unlinked commits may be the student's
        ([MATE, NOBODY], 3, None, ["Python"]),
    ],
)
def test_languages_with_files_nobody_checked_are_recorded(
    tmp_path: Path, contributors: Any, files: int, token: str | None, unread: list[str]
) -> None:
    [repo] = Account(contributors, files=files).fetch(tmp_path, token=token)
    assert repo.unread_languages == unread


def test_a_cut_file_list_leaves_every_language_unread(tmp_path: Path) -> None:
    fake = Account([ME, MATE])
    entries = [{"path": "web.py", "type": "blob", "size": 500}]
    listing = {"tree": entries, "truncated": True}
    fake.answer("/repos/test-student/r0/git/trees/main?recursive=1", listing)
    [repo] = fake.fetch(tmp_path)
    assert repo.unread_languages == ["Python"]


def test_without_a_list_of_contributors_every_language_is_unread(tmp_path: Path) -> None:
    fake = Account(None)
    fake.override("/repos/test-student/r0/contributors?anon=1&per_page=100", 204)
    [repo] = fake.fetch(tmp_path)
    assert repo.unread_languages == ["Python"]
