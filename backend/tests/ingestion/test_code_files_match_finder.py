"""The skill finder (app/skills/code_finder.py) has rules for many kinds of files, and
choose_code_files decides which files it ever gets. This test keeps the two together: every
file of the made-up repos (M18.6) in which the finder finds a skill must be chosen when it's
in a repo's file list."""

from collections import defaultdict

import pytest

from app.ingestion.code_files import choose_code_files, looks_generated
from app.ingestion.github_repos import RepoInfo
from app.skills.code_finder import find_in_code
from app.skills.index import SkillIndex
from eval.code_cases import CASES_DIR, HELD_OUT_DIR, load_cases

NEVER_CHOSEN = {
    "src/timer.scss": "a style sheet would take a place from code, and the share of SCSS in "
    "the repo's languages shows Sass already",
}
"""Path -> why we don't read it although the finder could use it."""

REPOS = [
    pytest.param(repo, id=repo.full_name)
    for folder in (CASES_DIR, HELD_OUT_DIR)
    for case in load_cases(folder)
    for repo in case.github.repos
    if repo.code_files
]


@pytest.fixture(scope="module")
def index() -> SkillIndex:
    return SkillIndex.from_csv()


@pytest.mark.parametrize("repo", REPOS)
def test_every_file_that_shows_a_skill_is_chosen(repo: RepoInfo, index: SkillIndex) -> None:
    showing: dict[str, set[str]] = defaultdict(set)
    for finding in find_in_code(repo, index, owned=True, weight=1.0):
        showing[finding.location["path"]].update(finding.skill_ids)
    tree = [
        {"path": f.path, "type": "blob", "mode": "100644", "size": len(f.content.encode())}
        for f in repo.code_files
    ]
    chosen = {file.path for file in choose_code_files(tree, repo.languages)}
    read = {f.path for f in repo.code_files if f.path in chosen and not looks_generated(f.content)}

    missed = {path: skills for path, skills in showing.items() if path not in read}
    assert {path: s for path, s in missed.items() if path not in NEVER_CHOSEN} == {}
