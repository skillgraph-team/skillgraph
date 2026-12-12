"""Sign up, log in, log out, and "who am I" (M3.1, D-015).

POST /auth/signup  {email, password, preferred_language?} → 201 user, sets the login cookie
POST /auth/login   {email, password}                     → 200 user, sets the login cookie
POST /auth/logout                                        → 204, removes the login cookie
GET  /auth/me                                            → 200 user (needs a login)
POST /auth/password {current_password, new_password}     → 204 (needs a login, M3.10);
                    the user stays logged in
POST /auth/forgot-password {email}                       → 202 always the same answer;
                    a one-time reset link is emailed if the account exists (M13.9)
POST /auth/reset-password {token, password}              → 204, or 400
                    `invalid_or_expired_link` (used, expired after 30 min, or unknown)
POST /auth/verify-email {token}                          → 204, or 400 as above
POST /auth/verify-email/send                             → 202 a new verification email
                    (needs a login), 409 `already_verified`
Sign-up also emails a verification link. Emails: app/services/account_emails.py.

Errors: 409 `email_taken`, 401 `invalid_credentials` (same for unknown email and wrong
password), 429 `too_many_attempts` with `Retry-After` (5 failed logins for that email, or
30 from that address, in 15 minutes: app/auth/rate_limit.py; an unknown email counts the
same, so the limit can't tell which emails have an account), 403 `wrong_password`
(wrong current password when changing it; a 403, not a 401, so the frontend doesn't take
it for "logged out"), 422 for invalid input (FastAPI's standard validation answer).
"""

import logging
import re
import smtplib
import uuid
from collections.abc import Callable
from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import AfterValidator, BaseModel, ConfigDict, Field

from app.api.current_user import CurrentUser
from app.auth.cookies import clear_login_cookie, set_login_cookie
from app.auth.rate_limit import get_login_limiter
from app.auth.tokens import create_token
from app.config import Settings, get_settings
from app.db.models import User
from app.db.session import DbSession
from app.db.values import Language
from app.services import account_emails, usage
from app.services.accounts import (
    EmailTakenError,
    InvalidCredentialsError,
    WrongPasswordError,
    change_password,
    log_in,
    sign_up,
)

router = APIRouter(prefix="/auth", tags=["auth"])
logger = logging.getLogger(__name__)

# Deliberately simple: something@something.something. The real check is that the user
# can log in with it; sending email isn't part of the MVP.
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _normalise_email(value: str) -> str:
    value = value.strip().lower()
    if not _EMAIL.match(value):
        raise ValueError("not an email address")
    return value


Email = Annotated[str, Field(max_length=320), AfterValidator(_normalise_email)]
# Max 128: argon2 handles any length, but huge inputs would only waste server time.
Password = Annotated[str, Field(min_length=8, max_length=128)]


class SignUpRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: Email
    password: Password
    preferred_language: Language = "en"


class LogInRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: Email
    password: Annotated[str, Field(max_length=128)]


class ChangePasswordRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    current_password: Annotated[str, Field(max_length=128)]
    new_password: Password  # the sign-up rules (T-069)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    preferred_language: Language
    is_platform_admin: bool
    email_verified: bool
    """The owner confirmed the address (M13.9); until then only account emails go to it."""
    """Shows the moderation screen (M13.8); the backend checks it again on every call."""


def _log_in_response(response: Response, user: User) -> UserOut:
    settings = get_settings()
    token = create_token(
        user.id,
        secret=settings.secret_key,
        lifetime=timedelta(hours=settings.login_lifetime_hours),
    )
    set_login_cookie(response, token)
    return UserOut.model_validate(user)


@router.post("/signup", status_code=status.HTTP_201_CREATED)
def signup(
    body: SignUpRequest,
    session: DbSession,
    response: Response,
    settings: Annotated[Settings, Depends(get_settings)],
) -> UserOut:
    try:
        user = sign_up(
            session, email=body.email, password=body.password, language=body.preferred_language
        )
    except EmailTakenError:
        raise HTTPException(status.HTTP_409_CONFLICT, detail={"code": "email_taken"}) from None
    _try_to_send(lambda: account_emails.send_verification(session, user, settings))
    usage.count(session, "signed_up")
    session.commit()
    return _log_in_response(response, user)


@router.post("/login")
def login(body: LogInRequest, session: DbSession, request: Request, response: Response) -> UserOut:
    limiter = get_login_limiter()
    email = f"email:{body.email}"
    # Behind Render's proxy, uvicorn's --proxy-headers makes this the visitor's address.
    address = f"address:{request.client.host if request.client else 'unknown'}"
    wait = limiter.wait(email, address)
    if wait is not None:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            detail={"code": "too_many_attempts"},
            headers={"Retry-After": str(max(1, round(wait)))},
        )
    try:
        user = log_in(session, email=body.email, password=body.password)
    except InvalidCredentialsError:
        limiter.fail(email, address)
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, detail={"code": "invalid_credentials"}
        ) from None
    limiter.succeed(email)
    return _log_in_response(response, user)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(response: Response) -> None:
    clear_login_cookie(response)


@router.get("/me")
def me(user: CurrentUser) -> UserOut:
    return UserOut.model_validate(user)


class EmailIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: Email


class TokenIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token: str = Field(min_length=1, max_length=200)


class ResetIn(TokenIn):
    password: Password


def _try_to_send(action: Callable[[], None]) -> None:
    """An email that can't be sent (provider down) mustn't break the request: it's
    logged with its traceback, and the user can ask again."""
    try:
        action()
    except (OSError, smtplib.SMTPException):
        logger.exception("could not send an email")


def _invalid_link() -> HTTPException:
    return HTTPException(
        status.HTTP_400_BAD_REQUEST, detail={"code": account_emails.InvalidLinkError.code}
    )


@router.post("/forgot-password", status_code=status.HTTP_202_ACCEPTED)
def forgot_password(
    body: EmailIn, session: DbSession, settings: Annotated[Settings, Depends(get_settings)]
) -> dict[str, str]:
    """Always the same answer, so it never tells whether an account exists (M13.9)."""
    _try_to_send(lambda: account_emails.request_password_reset(session, body.email, settings))
    session.commit()
    return {"status": "sent_if_account_exists"}


@router.post("/reset-password", status_code=status.HTTP_204_NO_CONTENT)
def reset_password(body: ResetIn, session: DbSession) -> Response:
    try:
        account_emails.reset_password(session, body.token, body.password)
    except account_emails.InvalidLinkError:
        raise _invalid_link() from None
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/verify-email", status_code=status.HTTP_204_NO_CONTENT)
def verify_email(body: TokenIn, session: DbSession) -> Response:
    try:
        account_emails.verify_email(session, body.token)
    except account_emails.InvalidLinkError:
        raise _invalid_link() from None
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/verify-email/send", status_code=status.HTTP_202_ACCEPTED)
def send_verification(
    user: CurrentUser, session: DbSession, settings: Annotated[Settings, Depends(get_settings)]
) -> dict[str, str]:
    try:
        _try_to_send(lambda: account_emails.send_verification(session, user, settings))
    except account_emails.AlreadyVerifiedError as error:
        raise HTTPException(status.HTTP_409_CONFLICT, detail={"code": error.code}) from None
    session.commit()
    return {"status": "sent"}


@router.post("/password", status_code=status.HTTP_204_NO_CONTENT)
def change_my_password(body: ChangePasswordRequest, user: CurrentUser, session: DbSession) -> None:
    try:
        change_password(session, user, current=body.current_password, new=body.new_password)
    except WrongPasswordError:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail={"code": "wrong_password"}) from None
    session.commit()
