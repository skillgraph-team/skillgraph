"""A user's sources as a list, and deleting one (M3.7, for the sources screen).

Deleting a CV removes its row first, and its file after the commit (as for an account,
app/services/accounts.py). The source's evidence goes with the row (ON DELETE CASCADE).
Deleting a GitHub repo also deletes GitHub's saved answers about it, and what the agents'
runs kept of it (app/services/run_privacy.py). One of the user's own
repos only stays away until the next import, which brings it back; one they added by name
(M18.4) doesn't come back. Withdrawing GitHub consent removes them all
(app/services/github_imports.py).

Only CVs, GitHub repos and organizations' confirmations of a skill (M11.12: deleting
one removes `assessed`) are listed and deletable here. A manual project's source is
managed with the project (app/services/manual_projects.py), so here it is "not found".
After a delete, skills left without evidence are removed and the rest recomputed
(M4.10, `recompute_skills`), in the same transaction.
"""

import uuid
from collections.abc import Callable
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Source, User
from app.db.values import CV_KINDS
from app.ingestion.github_client import forget_cached_repos
from app.services.github_consent import github_data_since
from app.services.profiles import get_or_create_profile
from app.services.run_privacy import forget_runs
from app.services.skill_profile import recompute_skills
from app.services.user_lock import lock_user

LISTED_KINDS = (*CV_KINDS, "github_repo", "portfolio", "certificate", "confirmation")


class SourceNotFoundError(Exception):
    """No source with this id belongs to the user."""


def list_sources(session: Session, user: User) -> list[Source]:
    """Newest first; sources added at the same moment by title."""
    query = (
        select(Source)
        .where(Source.user_id == user.id, Source.kind.in_(LISTED_KINDS))
        .order_by(Source.created_at.desc(), Source.title)
    )
    return list(session.scalars(query))


def delete_source(
    session: Session,
    user: User,
    source_id: uuid.UUID,
    *,
    upload_dir: Path,
    github_cache_dir: Path,
) -> Callable[[], None]:
    """Deletes the row and returns the step that deletes its files: run it after the
    commit (a failed commit then loses nothing)."""
    lock_user(session, user)
    source = session.scalar(
        select(Source).where(
            Source.id == source_id, Source.user_id == user.id, Source.kind.in_(LISTED_KINDS)
        )
    )
    if source is None:
        raise SourceNotFoundError
    # storage_path is `<user id>/<source id>.<ext>`, written by us (cv_uploads.py).
    stored = upload_dir / source.storage_path if source.storage_path else None
    repos = [source.title] if source.kind == "github_repo" else []
    session.delete(source)
    session.flush()
    recompute_skills(session, user)
    if repos:
        since = github_data_since(get_or_create_profile(session, user), user)
        if since:
            forget_runs(session, user, since=since)

    def delete_files() -> None:
        if stored:
            stored.unlink(missing_ok=True)
        if repos:
            forget_cached_repos(github_cache_dir, repos)

    return delete_files
