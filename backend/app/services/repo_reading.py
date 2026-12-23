"""Whether the profile was built from the GitHub repos as they are now (M18.5): until it
is, comparing the CV with the code would say "only on your CV" about code nobody read.

A finished profile build marks each repo source it read (`READ_MARK` in `details`, so no
migration). An import replaces `details`, which removes the mark, and a new repo has none.
Only a whole build marks: a self-test or a confirmation on an agent-built profile doesn't.
A repo built before the mark existed counts as not read, which is right: builds didn't
read code then. Flushes but never commits.
"""

import uuid
from typing import Literal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import Source
from app.services.source_fingerprint import READ_MARK

ReposState = Literal["none", "not_read", "read"]
"""No repo imported / imported (or changed) since the last build / all read by it."""


def mark_read(source: Source) -> None:
    source.details = {**(source.details or {}), READ_MARK: True}


def mark_repos_read(session: Session, user_id: uuid.UUID) -> None:
    """The weekly re-sync imported exactly what the last build read: nothing to build."""
    repos = select(Source).where(Source.user_id == user_id, Source.kind == "github_repo")
    for source in session.scalars(repos):
        mark_read(source)
    session.flush()


def repos_state(session: Session, user_id: uuid.UUID) -> ReposState:
    total, read = session.execute(
        select(func.count(), func.count().filter(Source.details.has_key(READ_MARK))).where(
            Source.user_id == user_id, Source.kind == "github_repo"
        )
    ).one()
    if total == 0:
        return "none"
    return "read" if read == total else "not_read"
