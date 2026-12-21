"""Sending through SMTP (D-024): STARTTLS checks the server's certificate and host name,
so a man in the middle can't read the login or the one-time links. No network: a fake
`smtplib.SMTP` records what it was asked."""

import ssl
from typing import Any

import pytest

from app.config import Settings
from app.email.sender import Email, send


class FakeSmtp:
    calls: list[tuple[str, Any]] = []

    def __init__(self, host: str, port: int, timeout: float) -> None:
        pass

    def __enter__(self) -> "FakeSmtp":
        return self

    def __exit__(self, *exc: object) -> None:
        pass

    def starttls(self, context: ssl.SSLContext | None = None) -> None:
        self.calls.append(("starttls", context))

    def login(self, user: str, password: str) -> None:
        self.calls.append(("login", user))

    def send_message(self, message: object) -> None:
        self.calls.append(("send", None))


def test_starttls_verifies_the_certificate_and_host_name(monkeypatch: pytest.MonkeyPatch) -> None:
    FakeSmtp.calls = []
    monkeypatch.setattr("smtplib.SMTP", FakeSmtp)
    settings = Settings(email_mode="smtp", smtp_host="smtp.example", smtp_user="u")
    send(Email(to="a@example.com", kind="verify_email", subject="s", text="t"), settings)

    kind, context = FakeSmtp.calls[0]
    assert kind == "starttls"
    assert isinstance(context, ssl.SSLContext)
    assert context.verify_mode == ssl.CERT_REQUIRED and context.check_hostname
    assert [c[0] for c in FakeSmtp.calls] == ["starttls", "login", "send"]
