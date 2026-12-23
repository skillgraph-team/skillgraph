"""Repos the user adds by name (M18.4, D-048): mostly team repos, owned by someone else.

`add_repo` reads one repo and saves it like an imported one, marked `added_by_user`. It
needs the consent and the username of a first import. A repo that's already there is
refreshed (and marked, so it stays when it leaves the user's own list).

`refresh_added` reads them again for a new import or the weekly re-sync:
- read: the new data replaces the old;
- gone (deleted, private, now a fork, or no commits by the user any more): reported as
  gone, and the import deletes it, as it does with the user's own repos;
- can't be read now (GitHub down, request limit reached): the old data stays.

**Requests.** Without a token GitHub allows 60 an hour and the user's own repos can take 59,
so an added repo is only read again while REPO_REQUESTS still fit. Otherwise its old data
stays; adding it again refreshes it. With a token all are refreshed.
"""

import logging
from collections.abc import Iterable
from dataclasses import dataclass, field

from sqlalchemy.orm import Session

from app.db.models import Source, User
from app.ingestion.github_client import GitHubClient, GitHubError, GitHubRateLimitError
from app.ingestion.github_repos import (
    REPO_REQUESTS,
    NoCommitsInRepoError,
    RepoInfo,
    RepoIsForkError,
    RepoNotFoundError,
    fetch_repo,
)
from app.services.github_consent import GitHubConsentRequiredError, has_github_consent
from app.services.profiles import get_or_create_profile
from app.services.repo_sources import (
    asking_github,
    is_added,
    repo_sources,
    save_repo,
)
from app.services.skill_profile import recompute_skills

logger = logging.getLogger(__name__)

MAX_ADDED_REPOS = 5
REQUESTS_WITHOUT_TOKEN = 60


class GitHubUsernameRequiredError(Exception):
    """No GitHub account imported yet: we can't tell which commits are the user's."""

    code = "github_username_required"


class TooManyAddedReposError(Exception):
    code = "github_repo_limit_reached"


def add_repo(session: Session, user: User, full_name: str, *, client: GitHubClient) -> Source:
    """Flushes but never commits. Nothing is saved if GitHub fails."""
    profile = get_or_create_profile(session, user)
    if not has_github_consent(profile):
        raise GitHubConsentRequiredError  # checked before asking GitHub anything
    username = profile.github_username
    if not username:
        raise GitHubUsernameRequiredError
    _check_limit(repo_sources(session, user), full_name)
    asked = [full_name]
    with asking_github(session, user, username, forget=lambda: client.forget_user(username, asked)):
        repo = fetch_repo(client, username, full_name)
        asked.append(repo.full_name)
    if repo.full_name.lower() != full_name.lower():
        client.forget_repos([full_name])  # renamed: we only know the new name from now on

    existing = repo_sources(session, user, fresh=True)
    _check_limit(existing, repo.full_name)
    source = save_repo(session, user, existing.get(repo.full_name.lower()), repo)
    session.flush()
    recompute_skills(session, user, cause="new_source")
    return source


def _check_limit(existing: dict[str, Source], full_name: str) -> None:
    others = [s for name, s in existing.items() if is_added(s) and name != full_name.lower()]
    if len(others) >= MAX_ADDED_REPOS:
        raise TooManyAddedReposError


@dataclass
class Refreshed:
    repos: dict[str, RepoInfo] = field(default_factory=dict)
    """By the name they had before, in lower case."""
    gone: set[str] = field(default_factory=set)


def refresh_added(
    client: GitHubClient, username: str, names: Iterable[str], *, requests_before: int
) -> Refreshed:
    """`requests_before`: `client.api_requests` when this user's import started."""
    result = Refreshed()
    for name in names:
        spent = client.api_requests - requests_before
        if not client.has_token and spent + REPO_REQUESTS > REQUESTS_WITHOUT_TOKEN:
            logger.info("added repos not refreshed: GitHub's request limit would be passed")
            break
        try:
            result.repos[name] = fetch_repo(client, username, name)
        except (RepoNotFoundError, RepoIsForkError, NoCommitsInRepoError):
            result.gone.add(name)
        except GitHubError as error:
            logger.warning("an added repo keeps its old data: %s", error.code)
            if isinstance(error, GitHubRateLimitError):
                break  # the others would get the same answer
    return result
