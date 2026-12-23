"""The `sources` rows of a user's GitHub repos (kind `github_repo`), shared by the import
(github_imports.py) and the repos added by name (added_repos.py).

Each row:
- `title`: the repo's full name, `owner/repo`;
- `text`: the README, exactly as written (empty when there is none);
- `language`: the README's language (en / fr / ar / other); `other` without a README,
  since code itself counts as `other`;
- `details`: everything else from `RepoInfo` (fork flag, language shares, topics,
  commit counts, dependency files, code files, AI credit...).
"""

from collections.abc import Callable, Iterator
from contextlib import contextmanager

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Profile, Source, User
from app.ingestion.github_repos import RepoInfo
from app.ingestion.language import detect_language
from app.services.github_consent import GitHubConsentRequiredError, has_github_consent
from app.services.user_lock import lock_user


def repo_sources(session: Session, user: User, *, fresh: bool = False) -> dict[str, Source]:
    """By full name in lower case, in the order they were added. `fresh`: also read again
    the rows this session already loaded (after `asking_github`)."""
    query = (
        select(Source)
        .where(Source.user_id == user.id, Source.kind == "github_repo")
        .order_by(Source.created_at, Source.title)
        .execution_options(populate_existing=fresh)
    )
    return {source.title.lower(): source for source in session.scalars(query)}


@contextmanager
def asking_github(
    session: Session,
    user: User,
    username: str | None,
    *,
    forget: Callable[[], None],
    known: bool = False,
) -> Iterator[None]:
    """Around the requests to GitHub, which take seconds. After them the user is locked
    (user_lock.py) and we may save, or `GitHubConsentRequiredError` is raised: meanwhile
    the user withdrew their consent, deleted their account, or imported another username
    than `username`, the one saved before.

    Then nobody else will delete the answers we have just cached, so `forget` must. When the
    requests fail, the same goes for a username or repo we hadn't saved: a later withdrawal
    couldn't know about it. What's `known` keeps its answers for the next try."""
    try:
        yield
    except Exception:
        if not _still_allowed(session, user, username) or not known:
            forget()
        raise
    if not _still_allowed(session, user, username):
        forget()
        raise GitHubConsentRequiredError


def _still_allowed(session: Session, user: User, username: str | None) -> bool:
    lock_user(session, user)
    profile = session.scalar(
        select(Profile)
        .where(Profile.user_id == user.id)
        .execution_options(populate_existing=True)  # what we read before the lock may be old
    )
    return (
        profile is not None and has_github_consent(profile) and profile.github_username == username
    )


def imported_repos(session: Session, user: User) -> list[str]:
    """The full names (`owner/repo`) of the repos imported for this user."""
    query = select(Source.title).where(Source.user_id == user.id, Source.kind == "github_repo")
    return list(session.scalars(query))


def is_added(source: Source) -> bool:
    """The user added this repo by name; it isn't (only) in their own list."""
    return bool((source.details or {}).get("added_by_user"))


def save_repo(session: Session, user: User, source: Source | None, repo: RepoInfo) -> Source:
    """Fill the repo's row, a new one when `source` is None."""
    if source is None:
        source = Source(user_id=user.id, kind="github_repo")
        session.add(source)
    readme = repo.readme.content if repo.readme else None
    source.title = repo.full_name
    source.text = readme
    source.language = detect_language(readme) if readme else "other"
    source.details = repo.model_dump(mode="json", exclude={"full_name"})
    return source
