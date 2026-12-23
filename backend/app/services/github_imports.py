"""GitHub import (M3.6): fetch a username's public repos and save one `sources` row per
repo (kind `github_repo`). How the repos are read: app/ingestion/github_repos.py.

What a row holds: app/services/repo_sources.py.

Importing again updates the same rows (matched by repo name), so their ids and the
evidence pointing at them stay. Repos that are gone, or belonged to an earlier
username, are deleted with their evidence. The username is saved on the profile.
Repos the user added by name (M18.4) aren't in the username's list: they're read again
after it, and kept as they are when they can't be read (app/services/added_repos.py).

Nothing is saved if GitHub fails part-way: the error is raised before any row is
touched. Like the other services this flushes but never commits.

Consent (M3.9): the import refuses (`GitHubConsentRequiredError`) until the user has
agreed (`give_consent`; which consent counts: app/services/github_consent.py). `withdraw_consent`
takes it back and deletes everything imported from GitHub: the repo sources (and
their evidence, by cascade), what the agents' runs kept of
them (app/services/run_privacy.py), the saved username, and the cached GitHub answers
(`imported_repos` names the repos, so that other people's repos are covered too).
Importing under another username also deletes the cached answers about the earlier one.

After an import or a withdrawal, skills left without evidence are removed and the rest
recomputed (M4.10, `recompute_skills`).
"""

from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.db.models import Profile, Source, User
from app.db.values import ProfileChangeCause
from app.ingestion.github_client import GitHubClient, forget_cached_user
from app.ingestion.github_repos import fetch_repos
from app.services.added_repos import refresh_added
from app.services.github_consent import (
    GitHubConsentRequiredError,
    github_data_since,
    has_github_consent,
)
from app.services.profiles import get_or_create_profile
from app.services.repo_sources import (
    asking_github,
    imported_repos,
    is_added,
    repo_sources,
    save_repo,
)
from app.services.run_privacy import forget_runs
from app.services.skill_profile import recompute_skills
from app.services.user_lock import lock_user


def import_github(
    session: Session,
    user: User,
    username: str,
    *,
    client: GitHubClient,
    max_repos: int,
    cause: ProfileChangeCause = "new_source",
) -> Sequence[Source]:
    profile = get_or_create_profile(session, user)
    if not has_github_consent(profile):
        raise GitHubConsentRequiredError  # checked before asking GitHub anything
    earlier = profile.github_username
    same_user = earlier is not None and earlier.lower() == username.lower()

    known = repo_sources(session, user) if same_user else {}
    to_refresh = [name for name, source in known.items() if is_added(source)]

    # Everything is asked first: an error here leaves the saved repos as they are.
    before = client.api_requests
    with asking_github(
        session,
        user,
        earlier,
        forget=lambda: client.forget_user(username, known),
        known=same_user,
    ):
        repos = fetch_repos(client, username, max_repos=max_repos)
        listed = {repo.full_name.lower() for repo in repos}
        added = refresh_added(
            client,
            username,
            [name for name in to_refresh if name not in listed],
            requests_before=before,
        )

    existing = repo_sources(session, user, fresh=True)
    # `known` too: a repo removed while we asked GitHub has answers in the cache again.
    names = {*known, *existing, *(repo.full_name.lower() for repo in added.repos.values())}
    profile.github_username = username
    saved = []
    for repo in repos:
        source = existing.pop(repo.full_name.lower(), None)
        # Added by name and in the list too: stored once, and it stays if it leaves the list.
        repo.added_by_user = same_user and source is not None and is_added(source)
        saved.append(save_repo(session, user, source, repo))
    for name, source in existing.items():
        refreshed = added.repos.get(name)
        if not same_user or not is_added(source) or name in added.gone:
            session.delete(source)
        elif refreshed is None:
            saved.append(source)  # couldn't be read now
        elif refreshed.full_name.lower() in listed:
            session.delete(source)  # renamed to a repo we have already
        else:
            listed.add(refreshed.full_name.lower())
            saved.append(save_repo(session, user, source, refreshed))
    session.flush()
    recompute_skills(session, user, cause=cause)
    if earlier and not same_user:
        if since := github_data_since(profile, user):
            forget_runs(session, user, since=since)
        client.forget_user(earlier, names)
    else:
        kept = {source.title.lower() for source in saved}
        client.forget_repos(names - kept)
    return saved


def give_consent(session: Session, user: User) -> Profile:
    """Record that the user agrees. Agreeing again keeps the first time, unless
    that was to an older text (app/services/github_consent.py)."""
    profile = get_or_create_profile(session, user)
    if not has_github_consent(profile):
        profile.github_consent_at = datetime.now(UTC)
        session.flush()
    return profile


def withdraw_consent(session: Session, user: User, *, cache_dir: Path) -> None:
    profile = get_or_create_profile(session, user)
    lock_user(session, user)  # an import that is saving finishes first, and is deleted below
    session.refresh(profile)
    username, repos = profile.github_username, imported_repos(session, user)
    since = github_data_since(profile, user)
    session.execute(delete(Source).where(Source.user_id == user.id, Source.kind == "github_repo"))
    profile.github_consent_at = None
    profile.github_username = None
    session.flush()
    session.expire_all()  # sources loaded before the delete must not be reused
    recompute_skills(session, user)
    if since:
        forget_runs(session, user, since=since)
    if username:
        forget_cached_user(cache_dir, username, repos)
