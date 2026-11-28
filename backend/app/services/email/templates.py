"""Render the email templates in backend/app/emails/ (plain text and HTML).

Values are filled with string.Template; in the HTML version every value is escaped.
"""

from __future__ import annotations

import html
from pathlib import Path
from string import Template

from app.services.email.service import OutgoingEmail

TEMPLATE_DIR = Path(__file__).resolve().parents[2] / "emails"

SUBJECTS = {
    "verify_email": "Your RegIntel Finance verification code",
    "reset_code": "Your RegIntel Finance password reset code",
    "password_changed": "Your RegIntel Finance password was changed",
    "account_exists": "RegIntel Finance: an account already exists for this email",
}


def _read(name: str) -> str:
    return (TEMPLATE_DIR / name).read_text(encoding="utf-8")


def render(template: str, to: str, **values: str) -> OutgoingEmail:
    if template not in SUBJECTS:
        raise KeyError(template)
    subject = SUBJECTS[template]
    plain_values = {k: str(v) for k, v in values.items()}
    text = Template(_read(f"{template}.txt")).safe_substitute(plain_values)
    escaped = {k: html.escape(v) for k, v in plain_values.items()}
    body = Template(_read(f"{template}.html")).safe_substitute(escaped)
    page = Template(_read("layout.html")).safe_substitute(subject=html.escape(subject), body=body)
    return OutgoingEmail(to=to, subject=subject, text=text, html=page, template=template)
