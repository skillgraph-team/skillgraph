"""One change of a user's sources and skills at a time (M18.4).

    lock_user(session, user)   # before reading what you're about to change

Imports, builds, removals and the withdrawal of a consent all read, then write. Without
the lock, one could save what another is deleting. Whoever comes second waits for the
first one's commit, so read (or refresh) everything you decide on **after** this call.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import User


def lock_user(session: Session, user: User, *, deleting: bool = False) -> None:
    """Until the commit or rollback. Someone saving a row that points to the user (a run
    logging a step) doesn't wait, unless we're `deleting` the user. Locks nothing if the
    account is already gone."""
    query = select(User.id).where(User.id == user.id)
    session.execute(query.with_for_update(key_share=not deleting))
