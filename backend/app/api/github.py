"""GitHub import (M3.6, D-009: public data by username, no GitHub login).

POST /sources/github        {"username": "..."} → 200 the user's repo sources: their own,
                            newest push first, then the ones they added by name
POST /sources/github/repo   {"repo": "owner/name" or its github.com address} → 200 the
                            repo's source (M18.4). Adding it again refreshes it

The first imports the username's public repos as `github_repo` sources (one per repo) and
saves the username on the profile. Importing again updates them
(app/services/github_imports.py). The second adds one repo the user has commits in, often a
team's (app/services/added_repos.py). Both answer like `GET /sources`: no file texts.

Errors (body `{"detail": {"code": ...}}`):
- 422 FastAPI validation error: not a valid GitHub username
- 403 `github_consent_required`: the user hasn't agreed yet (app/api/github_consent.py)
- 404 `github_user_not_found`: no GitHub account with that name
- 429 `github_rate_limited`: GitHub's request limit is used up; `reset_at` (ISO time, or
  null) says when to try again. Setting GITHUB_TOKEN raises the limit.
- 502 `github_unavailable`: GitHub couldn't be reached or answered with an error
Only for a repo by name:
- 422 `github_repo_name_invalid`: not a repo's name or github.com address
- 409 `github_username_required`: no GitHub username imported yet
- 409 `github_repo_limit_reached`: MAX_ADDED_REPOS repos added already
- 404 `github_repo_not_found`: no public repo with that name
- 422 `github_repo_is_fork`
- 422 `github_repo_no_commits`: no commit there is linked to the user's GitHub account
"""

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Annotated

import httpx
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select

from app.api.current_user import CurrentUser
from app.api.sources import SourceSummary, source_summary
from app.config import Settings, get_settings
from app.db.models import Profile
from app.db.session import DbSession
from app.ingestion.github_client import GitHubClient, GitHubError, GitHubRateLimitError
from app.ingestion.github_repos import (
    GitHubUserNotFoundError,
    NoCommitsInRepoError,
    RepoIsForkError,
    RepoNotFoundError,
)
from app.ingestion.repo_name import repo_name
from app.services import added_repos, github_imports, usage
from app.services.added_repos import GitHubUsernameRequiredError, TooManyAddedReposError
from app.services.github_consent import GitHubConsentRequiredError

router = APIRouter(prefix="/sources", tags=["sources"])

# GitHub's rules: letters, digits and single hyphens between them, at most 39 characters.
GITHUB_USERNAME = r"^[A-Za-z0-9](?:-?[A-Za-z0-9])*$"


class GitHubImportIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    username: str = Field(pattern=GITHUB_USERNAME, max_length=39)


class GitHubRepoIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    repo: str


_STATUS_OF: dict[type[Exception], int] = {
    GitHubConsentRequiredError: status.HTTP_403_FORBIDDEN,
    GitHubUserNotFoundError: status.HTTP_404_NOT_FOUND,
    GitHubUsernameRequiredError: status.HTTP_409_CONFLICT,
    TooManyAddedReposError: status.HTTP_409_CONFLICT,
    RepoNotFoundError: status.HTTP_404_NOT_FOUND,
    RepoIsForkError: status.HTTP_422_UNPROCESSABLE_CONTENT,
    NoCommitsInRepoError: status.HTTP_422_UNPROCESSABLE_CONTENT,
}


@contextmanager
def github_errors() -> Iterator[None]:
    """Turns the services' errors into the answers listed above."""
    try:
        yield
    except GitHubRateLimitError as error:
        reset_at = error.reset_at.isoformat() if error.reset_at else None
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS, detail={"code": error.code, "reset_at": reset_at}
        ) from None
    except (
        GitHubError,
        GitHubConsentRequiredError,
        GitHubUsernameRequiredError,
        TooManyAddedReposError,
    ) as error:
        code = _STATUS_OF.get(type(error), status.HTTP_502_BAD_GATEWAY)
        raise HTTPException(code, detail={"code": error.code}) from None


def get_github_client(
    settings: Annotated[Settings, Depends(get_settings)],
) -> Iterator[GitHubClient]:
    """One client per request. Tests replace this with a client on saved answers."""
    token = settings.github_token.get_secret_value() if settings.github_token else None
    with httpx.Client(
        base_url=settings.github_api_url, headers={"User-Agent": "skillgraph"}
    ) as http:
        yield GitHubClient(
            http,
            cache_dir=settings.github_cache_dir,
            cache_seconds=settings.github_cache_seconds,
            token=token,
        )


@router.post("/github")
def import_github(
    body: GitHubImportIn,
    user: CurrentUser,
    session: DbSession,
    client: Annotated[GitHubClient, Depends(get_github_client)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> list[SourceSummary]:
    with github_errors():
        sources = github_imports.import_github(
            session, user, body.username, client=client, max_repos=settings.github_max_repos
        )
    usage.count(session, "source_added")
    session.commit()
    return [source_summary(source, body.username) for source in sources]


@router.post("/github/repo")
def add_github_repo(
    body: GitHubRepoIn,
    user: CurrentUser,
    session: DbSession,
    client: Annotated[GitHubClient, Depends(get_github_client)],
) -> SourceSummary:
    full_name = repo_name(body.repo)
    if full_name is None:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, detail={"code": "github_repo_name_invalid"}
        )
    with github_errors():
        source = added_repos.add_repo(session, user, full_name, client=client)
    usage.count(session, "source_added")
    session.commit()
    username = session.scalar(select(Profile.github_username).where(Profile.user_id == user.id))
    return source_summary(source, username)
