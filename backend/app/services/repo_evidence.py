"""The skills the rules find in an imported GitHub repo (M4.3): rebuilds the repo's
`RepoInfo` from the source row (M3.6 stores it in `details`, the name in `title`) and runs
the repo finder (app/skills/repo_finder.py). Nothing is saved here.

`github_username` is the name the user gave on their profile: it decides whether the
repo counts as "owned by the person" (evidence model §3.2).
"""

from datetime import UTC, date, datetime

from app.db.models import Source
from app.ingestion.github_repos import RepoInfo
from app.skills.findings import Finding
from app.skills.index import SkillIndex
from app.skills.repo_finder import find_in_repo


class NotARepoError(Exception):
    """The source isn't a GitHub repo: a mistake in the calling code, not a user error,
    so it has no API error code."""


def repo_findings(
    source: Source,
    index: SkillIndex,
    *,
    github_username: str | None,
    today: date | None = None,
) -> list[Finding]:
    if source.kind != "github_repo":
        raise NotARepoError
    repo = RepoInfo.model_validate({**source.details, "full_name": source.title})
    return find_in_repo(
        repo, index, github_username=github_username, today=today or datetime.now(UTC).date()
    )
