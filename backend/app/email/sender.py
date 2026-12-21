"""Sending one email (M13.9, D-024).

`send(email, settings)`:
- `email_mode="file"` (development, tests): writes `<time>-<kind>.json` with to, kind,
  subject and text into `email_outbox`. Nothing leaves the machine.
- `email_mode="smtp"`: sends it with Python's `smtplib` through `smtp_host:smtp_port`
  (STARTTLS with the server's certificate and host name checked, then login if
  `smtp_user` is set), from `email_from`. Any provider with a free SMTP tier works;
  changing provider is only configuration.
Plain text only, UTF-8, so Arabic and French arrive as written.
"""

import json
import smtplib
import ssl
from datetime import UTC, datetime
from email.message import EmailMessage

from pydantic import BaseModel

from app.config import Settings
from app.db.values import EmailKind


class Email(BaseModel):
    to: str
    kind: EmailKind
    subject: str
    text: str


def send(email: Email, settings: Settings) -> None:
    if settings.email_mode == "file":
        settings.email_outbox.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%f")
        path = settings.email_outbox / f"{stamp}-{email.kind}.json"
        path.write_text(
            json.dumps(email.model_dump(), ensure_ascii=False, indent=2), encoding="utf-8"
        )
        return
    message = EmailMessage()
    message["From"] = settings.email_from
    message["To"] = email.to
    message["Subject"] = email.subject
    message.set_content(email.text)
    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=30) as smtp:
        smtp.starttls(context=ssl.create_default_context())
        if settings.smtp_user:
            password = settings.smtp_password.get_secret_value() if settings.smtp_password else ""
            smtp.login(settings.smtp_user, password)
        smtp.send_message(message)
