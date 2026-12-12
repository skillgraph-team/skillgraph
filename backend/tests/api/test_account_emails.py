"""Email: verification and password reset (M13.9, D-024). Needs the test database.

Emails are written to a temporary outbox folder, never sent: `smtplib.SMTP` is replaced
by something that fails the test if anything tries to connect.
- Sign-up sends a verification email in the account's language; its link works once.
- "Forgot password" answers the same whether the email exists or not; the reset link
  works once, expires after 30 minutes, and at most 3 are sent an hour.
- Until an address is verified, it gets only verification and reset emails.
"""

import json
import re
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db.models import EmailToken, User
from app.main import app
from app.services.account_emails import may_email
from tests.api.test_profile import PASSWORD, error_code, sign_up

NEW_PASSWORD = "another long password"


@pytest.fixture
def outbox(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    settings = Settings(email_mode="file", email_outbox=tmp_path, app_url="https://app.example")
    app.dependency_overrides[get_settings] = lambda: settings

    def no_network(*args: object, **kwargs: object) -> None:
        raise AssertionError("a test tried to send a real email")

    monkeypatch.setattr("smtplib.SMTP", no_network)
    return tmp_path


def emails(outbox: Path) -> list[dict[str, str]]:
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(outbox.glob("*.json"))]


def token_from(email: dict[str, str]) -> str:
    match = re.search(r"token=([\w-]+)", email["text"])
    assert match, email["text"]
    return match.group(1)


def test_sign_up_sends_a_verification_email_that_works_once(
    client: TestClient, outbox: Path
) -> None:
    client.post(
        "/auth/signup",
        json={"email": "new@example.com", "password": PASSWORD, "preferred_language": "fr"},
    )
    [email] = emails(outbox)
    assert email["to"] == "new@example.com" and email["kind"] == "verify_email"
    assert "https://app.example/verify-email?token=" in email["text"]
    assert "Confirmez" in email["subject"]  # French, the account's language
    assert client.get("/auth/me").json()["email_verified"] is False

    token = token_from(email)
    assert client.post("/auth/verify-email", json={"token": token}).status_code == 204
    assert client.get("/auth/me").json()["email_verified"] is True
    again = client.post("/auth/verify-email", json={"token": token})
    assert again.status_code == 400 and error_code(again) == "invalid_or_expired_link"


def test_forgot_password_never_says_whether_an_account_exists(
    client: TestClient, outbox: Path
) -> None:
    sign_up(client, "me@example.com")
    sent_before = len(emails(outbox))
    unknown = client.post("/auth/forgot-password", json={"email": "nobody@example.com"})
    known = client.post("/auth/forgot-password", json={"email": "me@example.com"})
    assert unknown.status_code == known.status_code == 202
    assert unknown.json() == known.json()
    assert [e["to"] for e in emails(outbox)[sent_before:]] == ["me@example.com"]


def test_a_reset_link_works_once(client: TestClient, outbox: Path) -> None:
    sign_up(client, "me@example.com")
    client.post("/auth/forgot-password", json={"email": "me@example.com"})
    token = token_from(next(e for e in emails(outbox) if e["kind"] == "reset_password"))
    reset = client.post("/auth/reset-password", json={"token": token, "password": NEW_PASSWORD})
    assert reset.status_code == 204
    client.cookies.clear()
    login = client.post("/auth/login", json={"email": "me@example.com", "password": NEW_PASSWORD})
    assert login.status_code == 200
    assert login.json()["email_verified"] is True  # they proved the address is theirs
    again = client.post("/auth/reset-password", json={"token": token, "password": PASSWORD})
    assert again.status_code == 400 and error_code(again) == "invalid_or_expired_link"


def test_a_reset_link_expires(client: TestClient, outbox: Path, db_session: Session) -> None:
    sign_up(client, "me@example.com")
    client.post("/auth/forgot-password", json={"email": "me@example.com"})
    token = token_from(next(e for e in emails(outbox) if e["kind"] == "reset_password"))
    db_session.execute(
        update(EmailToken).values(expires_at=datetime.now(UTC) - timedelta(minutes=1))
    )
    expired = client.post("/auth/reset-password", json={"token": token, "password": NEW_PASSWORD})
    assert expired.status_code == 400 and error_code(expired) == "invalid_or_expired_link"


def test_at_most_three_reset_emails_an_hour(client: TestClient, outbox: Path) -> None:
    sign_up(client, "me@example.com")
    for _ in range(5):
        assert (
            client.post("/auth/forgot-password", json={"email": "me@example.com"}).status_code
            == 202
        )
    assert sum(e["kind"] == "reset_password" for e in emails(outbox)) == 3


def test_an_unverified_address_gets_only_account_emails(
    client: TestClient, outbox: Path, db_session: Session
) -> None:
    sign_up(client, "me@example.com")
    user = db_session.scalars(select(User).where(User.email == "me@example.com")).one()
    assert may_email(user, "reset_password") and may_email(user, "verify_email")
    assert not may_email(user, "digest")
    user.email_verified_at = datetime.now(UTC)
    assert may_email(user, "digest")


def test_resending_the_verification_email(client: TestClient, outbox: Path) -> None:
    sign_up(client, "me@example.com")
    assert client.post("/auth/verify-email/send").status_code == 202
    assert sum(e["kind"] == "verify_email" for e in emails(outbox)) == 2
    client.post("/auth/verify-email", json={"token": token_from(emails(outbox)[-1])})
    done = client.post("/auth/verify-email/send")
    assert done.status_code == 409 and error_code(done) == "already_verified"
