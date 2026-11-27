"""Outgoing email with three backends.

- smtp:    any SMTP server (Brevo, Gmail app password, ...). Standard library only.
- console: development only. Prints the whole message, code included, to the server console.
           Refuses to run when ENVIRONMENT is production.
- memory:  tests. Messages collect in InMemoryBackend.outbox.

send_email() never raises: a failure is logged with the template name and a masked address,
never the code or the full address. Routes call it from a background task, so the request
does not wait for the mail server.
"""

from __future__ import annotations

import json
import logging
import smtplib
import ssl
from dataclasses import dataclass, field
from datetime import UTC, datetime
from email.message import EmailMessage as MimeMessage
from pathlib import Path
from typing import Protocol
from uuid import uuid4

from app.core.config import get_settings

logger = logging.getLogger("regintel.email")


class EmailConfigError(RuntimeError):
    """The email configuration is unsafe or incomplete for this environment."""


@dataclass(frozen=True)
class OutgoingEmail:
    to: str
    subject: str
    text: str
    html: str
    template: str


class EmailBackend(Protocol):
    def send(self, message: OutgoingEmail) -> None: ...


def mask_email(address: str) -> str:
    local, _, domain = address.partition("@")
    return f"{local[:1]}***@{domain}" if domain else "***"


class ConsoleBackend:
    def __init__(self) -> None:
        if get_settings().ENVIRONMENT == "production":
            raise EmailConfigError("The console email backend cannot run in production.")

    def send(self, message: OutgoingEmail) -> None:
        # print, not the logger: the code must never reach log files
        print(
            "\n" + "=" * 72 + "\n"
            f"[console email] To: {message.to}\nSubject: {message.subject}\n\n{message.text}\n"
            + "="
            * 72,
            flush=True,
        )


class FileBackend:
    """Development and test only: writes each message as a JSON file into EMAIL_FILE_DIR.

    Browser tests read verification codes from there instead of using fixed codes.
    Refuses to run when ENVIRONMENT is production.
    """

    def __init__(self) -> None:
        settings = get_settings()
        if settings.ENVIRONMENT == "production":
            raise EmailConfigError("The file email backend cannot run in production.")
        if not settings.EMAIL_FILE_DIR:
            raise EmailConfigError("EMAIL_BACKEND=file needs EMAIL_FILE_DIR.")
        self.folder = Path(settings.EMAIL_FILE_DIR)
        self.folder.mkdir(parents=True, exist_ok=True)

    def send(self, message: OutgoingEmail) -> None:
        stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%f")
        path = self.folder / f"{stamp}-{uuid4().hex[:8]}.json"
        path.write_text(
            json.dumps(
                {
                    "to": message.to,
                    "subject": message.subject,
                    "template": message.template,
                    "text": message.text,
                }
            ),
            encoding="utf-8",
        )


@dataclass
class InMemoryBackend:
    outbox: list[OutgoingEmail] = field(default_factory=list)

    def send(self, message: OutgoingEmail) -> None:
        self.outbox.append(message)


class SmtpBackend:
    def __init__(self) -> None:
        s = get_settings()
        missing = [n for n in ("SMTP_HOST", "MAIL_FROM") if not getattr(s, n)]
        if missing:
            raise EmailConfigError(f"Email backend smtp needs: {', '.join(missing)}")
        self.host, self.port = s.SMTP_HOST, s.SMTP_PORT
        self.user, self.password = s.SMTP_USER, s.SMTP_PASSWORD
        self.starttls, self.sender = s.SMTP_STARTTLS, s.MAIL_FROM

    def send(self, message: OutgoingEmail) -> None:
        mime = MimeMessage()
        mime["From"] = self.sender
        mime["To"] = message.to
        mime["Subject"] = message.subject
        mime.set_content(message.text)
        mime.add_alternative(message.html, subtype="html")
        with smtplib.SMTP(self.host, self.port, timeout=15) as smtp:
            if self.starttls:
                smtp.starttls(context=ssl.create_default_context())
            if self.user:
                smtp.login(self.user, self.password)
            smtp.send_message(mime)


_backend: EmailBackend | None = None


def _configured_name() -> str:
    s = get_settings()
    name = (s.EMAIL_BACKEND or "").strip().lower()
    if not name:
        name = "console" if s.ENVIRONMENT == "development" else "smtp"
    return name


def get_email_backend() -> EmailBackend:
    global _backend
    if _backend is None:
        name = _configured_name()
        if name == "console":
            _backend = ConsoleBackend()
        elif name == "smtp":
            _backend = SmtpBackend()
        elif name == "memory":
            _backend = InMemoryBackend()
        elif name == "file":
            _backend = FileBackend()
        else:
            raise EmailConfigError(f"Unknown EMAIL_BACKEND '{name}'")
    return _backend


def set_email_backend(backend: EmailBackend | None) -> None:
    """Tests install an InMemoryBackend; None resets to the configured backend."""
    global _backend
    _backend = backend


def ensure_email_config() -> None:
    """Startup check: the console backend never runs in production."""
    if get_settings().ENVIRONMENT == "production" and _configured_name() in ("console", "file"):
        raise EmailConfigError("EMAIL_BACKEND=console or file is not allowed in production.")


def send_email(message: OutgoingEmail) -> None:
    try:
        get_email_backend().send(message)
    except Exception as exc:  # noqa: BLE001 - a failed send must never reach the requester
        logger.warning(
            "Email '%s' to %s was not sent: %s",
            message.template,
            mask_email(message.to),
            type(exc).__name__,
        )
