"""Loads the test profiles every system is evaluated on (M1.5).

A profile is one JSON file in eval/data/profiles/ (made up, committed) or
eval/data/private/profiles/ (real and consented, never committed, D-013). It holds the
CV as extracted text and, optionally, the GitHub repos exactly as the GitHub import
(M3.6) would return them (`RepoInfo`), so the eval never calls GitHub.

`load_profiles()` reads the made-up ones; pass `PRIVATE_PROFILES_DIR` for the real ones.
How the profiles were written: eval/data/profiles/README.md.
"""

from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.ingestion.github_repos import RepoInfo

DATA_DIR = Path(__file__).parent / "data"
PROFILES_DIR = DATA_DIR / "profiles"
PRIVATE_PROFILES_DIR = DATA_DIR / "private" / "profiles"

FAKE_GITHUB_PREFIX = "skillgraph-fake-"
"""Made-up GitHub usernames are this plus the profile id; nobody fetches them."""

Level = Literal["l2", "l3", "bachelor", "bootcamp", "master", "recent_graduate", "bts"]
EvidenceAmount = Literal["cv_only", "cv_and_some_github", "cv_and_rich_github"]


class GitHubPart(BaseModel):
    model_config = ConfigDict(extra="forbid")

    username: str
    repos: list[RepoInfo]


class TestProfile(BaseModel):
    """One test profile. `about` is a note for the team, never input to a system."""

    model_config = ConfigDict(extra="forbid")
    __test__ = False  # not a pytest test class, despite the name

    id: str
    language: Literal["en", "fr"]
    level: Level
    focus: str
    evidence: EvidenceAmount
    about: str
    cv_text: str
    github: GitHubPart | None = None


def load_profiles(folder: Path = PROFILES_DIR) -> list[TestProfile]:
    """Every profile in `folder`, sorted by id. A missing folder gives an empty list."""
    files = sorted(folder.glob("*.json"))
    return [TestProfile.model_validate_json(f.read_text(encoding="utf-8")) for f in files]
