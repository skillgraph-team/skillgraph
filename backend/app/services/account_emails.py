"""Account emails (M13.9, D-024): address verification and password reset.

- `send_verification(user, settings)`: a one-time link (valid `VERIFY_HOURS`) to
  `/verify-email?token=…`, in the user's language. Sent at sign-up, and again on request.
- `verify_email(token)`: marks the address verified (`users.email_verified_at`).
- `request_password_reset(email, settings)`: if the address has an account, a one-time
  link (valid `RESET_MINUTES`) to `/reset-password?token=…`; at most `RESETS_PER_HOUR`
  an hour per account. The caller answers the same whether or not an account exists.
- `reset_password(token, password)`: sets the new password; the link has proved the
  address, so it is verified too.
- `may_email(user, kind)`: an unverified address gets only verification and reset emails;
  anything else (M13.10's digests) needs a verified one.

Tokens: 32 random bytes (`secrets.token_urlsafe`), only their SHA-256 hash stored; a
token works once and until it expires, else `InvalidLinkError`. Flushes, never commits.
"""

import hashlib
import secrets
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth.passwords import hash_password
from app.config import Settings
from app.db.models import EmailToken, User
from app.db.values import EmailKind, EmailPurpose, Language
from app.email.sender import Email, send
from app.email.templates import render

VERIFY_HOURS = 48
RESET_MINUTES = 30
RESETS_PER_HOUR = 3


class InvalidLinkError(Exception):
    code = "invalid_or_expired_link"


class AlreadyVerifiedError(Exception):
    code = "already_verified"


def may_email(user: User, kind: EmailKind) -> bool:
    return kind in ("reset_password", "verify_email") or user.email_verified_at is not None


def send_verification(session: Session, user: User, settings: Settings) -> None:
    if user.email_verified_at is not None:
        raise AlreadyVerifiedError
    token = _new_token(session, user.id, "verify_email", timedelta(hours=VERIFY_HOURS))
    _send(user, "verify_email", f"{settings.app_url}/verify-email?token={token}", settings,
          hours=VERIFY_HOURS)  # fmt: skip


def verify_email(session: Session, token: str) -> User:
    row = _use(session, token, "verify_email")
    user = session.get_one(User, row.user_id)
    user.email_verified_at = user.email_verified_at or datetime.now(UTC)
    session.flush()
    return user


def request_password_reset(session: Session, email: str, settings: Settings) -> None:
    user = session.scalar(select(User).where(User.email == email))
    if user is None:
        return
    recent = session.scalar(
        select(func.count())
        .select_from(EmailToken)
        .where(
            EmailToken.user_id == user.id,
            EmailToken.purpose == "reset_password",
            EmailToken.created_at >= datetime.now(UTC) - timedelta(hours=1),
        )
    )
    if (recent or 0) >= RESETS_PER_HOUR:
        return
    token = _new_token(session, user.id, "reset_password", timedelta(minutes=RESET_MINUTES))
    _send(user, "reset_password", f"{settings.app_url}/reset-password?token={token}", settings,
          minutes=RESET_MINUTES)  # fmt: skip


def reset_password(session: Session, token: str, password: str) -> None:
    row = _use(session, token, "reset_password")
    user = session.get_one(User, row.user_id)
    user.password_hash = hash_password(password)
    user.email_verified_at = user.email_verified_at or datetime.now(UTC)
    session.flush()


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _new_token(
    session: Session, user_id: uuid.UUID, purpose: EmailPurpose, valid: timedelta
) -> str:
    token = secrets.token_urlsafe(32)
    now = datetime.now(UTC)
    session.add(
        EmailToken(
            user_id=user_id,
            purpose=purpose,
            token_hash=_hash(token),
            expires_at=now + valid,
            created_at=now,
        )  # fmt: skip
    )
    session.flush()
    return token


def _use(session: Session, token: str, purpose: EmailPurpose) -> EmailToken:
    row = session.scalar(
        select(EmailToken)
        .where(EmailToken.token_hash == _hash(token), EmailToken.purpose == purpose)
        .with_for_update()  # two clicks at once: the second waits, then sees it used
    )
    now = datetime.now(UTC)
    if row is None or row.used_at is not None or row.expires_at <= now:
        raise InvalidLinkError
    row.used_at = now
    session.flush()
    return row


def _send(user: User, purpose: EmailPurpose, link: str, settings: Settings, **values: int) -> None:
    language: Language = user.preferred_language  # type: ignore[assignment]
    subject, text = render(purpose, language, link=link, **values)
    send(Email(to=user.email, kind=purpose, subject=subject, text=text), settings)
