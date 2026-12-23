"""The made-up repos with code that check code reading (M18.6): one JSON file per student in
eval/data/code_repos/. How they were written, and their limits: the README there.

Each file holds the repos as the GitHub import returns them (`RepoInfo`, with
`code_files`), and what the evidence model says about each skill:

- `expected`: `supports` (the repos demonstrate it), `weak` (they only hint at it), or
  `at_most_weak` (it may be found or not, but nothing supports it);
- `forbidden`: skills that must not be found at all, not even weakly.
"""

from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict

from eval.profiles import DATA_DIR, GitHubPart

CASES_DIR = DATA_DIR / "code_repos"
HELD_OUT_DIR = DATA_DIR / "code_repos_heldout"


class Expectation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    judgement: Literal["supports", "weak", "at_most_weak"]
    reason: str


class CodeCase(BaseModel):
    """One student. `about` and `traps` are notes for the team, never input to a system."""

    model_config = ConfigDict(extra="forbid")

    id: str
    language: Literal["en", "fr"]
    about: str
    traps: list[str]
    github: GitHubPart
    expected: dict[str, Expectation]
    forbidden: dict[str, str]
    """Skill id -> why it must not be found."""


def load_cases(folder: Path = CASES_DIR) -> list[CodeCase]:
    files = sorted(folder.glob("c*.json"))
    return [CodeCase.model_validate_json(f.read_text(encoding="utf-8")) for f in files]


def without_code(case: CodeCase) -> CodeCase:
    """The same repos as before M18: no code files."""
    copy = case.model_copy(deep=True)
    for repo in copy.github.repos:
        repo.code_files = []
    return copy
