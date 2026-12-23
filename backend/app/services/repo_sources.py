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

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Profile, Source, User
from app.ingestion.github_repos import RepoInfo
from app.ingestion.language import detect_language
from app.services.github_consent import GitHubConsentRequiredError, has_github_consent


def repo_sources(session: Session, user: User, *, lock: bool = False) -> dict[str, Source]:
    """By full name in lower case, in the order they were added. `lock`: about to change
    them, so another import of this user waits until we're done (no repo is saved twice).
    A run saving rows about the user doesn't wait (`key_share`)."""
    if lock:
        session.execute(select(User.id).where(User.id == user.id).with_for_update(key_share=True))
    query = (
        select(Source)
        .where(Source.user_id == user.id, Source.kind == "github_repo")
        .order_by(Source.created_at, Source.title)
        .execution_options(populate_existing=lock)  # what we read before the lock may be old
    )
    return {source.title.lower(): source for source in session.scalars(query)}


def check_still_allowed(session: Session, profile: Profile, username: str | None) -> None:
    """Call it before saving: asking GitHub takes seconds, and meanwhile the user may have
    withdrawn their consent or imported another username."""
    session.refresh(profile, ["github_consent_at", "github_username"])
    if not has_github_consent(profile) or profile.github_username != username:
        raise GitHubConsentRequiredError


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
