"""Accounts: create a user, check an email + password at login, change the password
(M3.10), delete an account.

Emails arrive already normalised (trimmed, lowercase) from the API schemas; the
database also refuses uppercase emails (T-057).

Deleting an account (M3.9) removes the rows first, then the files:
1. the `users` row; the database deletes every other personal row with it
   (ON DELETE CASCADE, see docs/design/schema.md and tests/db/test_delete_user.py);
2. after the commit, the user's upload folder `<upload_dir>/<user id>/` (their CVs, T-086);
3. and the cached GitHub answers about their username and their repos (T-093).
Files last: a failed commit then never leaves rows pointing to files that are gone.
"""

import shutil
from collections.abc import Callable
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.passwords import hash_password, verify_dummy, verify_password
from app.db.models import Profile, User
from app.db.values import Language
from app.ingestion.github_client import forget_cached_user
from app.services.repo_sources import imported_repos
from app.services.user_lock import lock_user


class EmailTakenError(Exception):
    """An account with this email already exists."""


class InvalidCredentialsError(Exception):
    """Unknown email or wrong password (deliberately not saying which)."""


class WrongPasswordError(Exception):
    """The logged-in user typed a password that isn't theirs (changing it, deleting)."""


def sign_up(session: Session, *, email: str, password: str, language: Language) -> User:
    user = User(email=email, password_hash=hash_password(password), preferred_language=language)
    try:
        # A savepoint, so a duplicate email only undoes this insert.
        with session.begin_nested():
            session.add(user)
    except IntegrityError as error:
        raise EmailTakenError from error
    return user


def log_in(session: Session, *, email: str, password: str) -> User:
    user = session.scalar(select(User).where(User.email == email))
    if user is None:
        verify_dummy(password)
        raise InvalidCredentialsError
    if not verify_password(password, user.password_hash):
        raise InvalidCredentialsError
    return user


def change_password(session: Session, user: User, *, current: str, new: str) -> None:
    """Replace the password hash. A wrong current password changes nothing.

    Logins already open (on this or another device) stay valid until they expire: tokens
    aren't stored on the server (D-015), so there is nothing to revoke.
    """
    if not verify_password(current, user.password_hash):
        raise WrongPasswordError
    user.password_hash = hash_password(new)
    session.flush()


def delete_account(
    session: Session, user: User, *, password: str, upload_dir: Path, github_cache_dir: Path
) -> Callable[[], None]:
    """Deletes the rows and returns the step that deletes the files: run it **after** the
    commit, so a failed commit never leaves rows pointing to files that are gone."""
    if not verify_password(password, user.password_hash):
        raise WrongPasswordError

    user_folder = upload_dir / str(user.id)  # the id is a UUID: it can't point elsewhere
    lock_user(session, user, deleting=True)  # an import that is saving finishes first
    username = session.scalar(select(Profile.github_username).where(Profile.user_id == user.id))
    repos = imported_repos(session, user)
    session.delete(user)
    session.flush()

    def delete_files() -> None:
        if user_folder.exists():
            shutil.rmtree(user_folder)
        if username:
            forget_cached_user(github_cache_dir, username, repos)

    return delete_files
