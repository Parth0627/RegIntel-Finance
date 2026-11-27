"""Email codes: sign-up verification and password reset (AUTH-3)."""

import logging
import re
from collections.abc import AsyncGenerator
from datetime import UTC, datetime, timedelta

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.auth import REFRESH_COOKIE
from app.core.config import get_settings
from app.db.session import get_db_session
from app.main import app
from app.models.auth import OtpChallenge, OtpPurpose, User
from app.services.auth import otp, passwords, tokens
from app.services.email import service as email_service
from app.services.email.service import ConsoleBackend, EmailConfigError, InMemoryBackend

PASSWORD = "Correct-Horse-Battery-7"
NEW_PASSWORD = "Another-Long-Secret-42"
CSRF = {"X-Requested-With": "XMLHttpRequest"}
CODE_RE = re.compile(r"\b(\d{6})\b")


@pytest.fixture(autouse=True)
def fast_bcrypt(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(passwords, "BCRYPT_ROUNDS", 4)


@pytest.fixture
def no_cooldown(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "OTP_RESEND_COOLDOWN_SECONDS", 0)


@pytest.fixture
async def client(test_db_session: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    async def override() -> AsyncGenerator[AsyncSession, None]:
        yield test_db_session

    app.dependency_overrides[get_db_session] = override
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://localhost") as c:
        yield c
    app.dependency_overrides.clear()


def last_code(mailbox: InMemoryBackend, email: str, template: str) -> str:
    message = [m for m in mailbox.outbox if m.to == email and m.template == template][-1]
    return CODE_RE.search(message.text).group(1)


async def register(client: AsyncClient, email: str = "asha@example.com"):
    return await client.post(
        "/v1/auth/register", json={"email": email, "password": PASSWORD, "display_name": "Asha"}
    )


async def register_verified(
    client: AsyncClient, mailbox: InMemoryBackend, email: str = "asha@example.com"
):
    assert (await register(client, email)).status_code == 202
    code = last_code(mailbox, email, "verify_email")
    assert (
        await client.post("/v1/auth/verify-email", json={"email": email, "code": code})
    ).status_code == 200


async def login(client: AsyncClient, email: str = "asha@example.com", password: str = PASSWORD):
    return await client.post("/v1/auth/login", json={"email": email, "password": password})


async def challenges(session: AsyncSession) -> list[OtpChallenge]:
    return list(
        (await session.execute(select(OtpChallenge).order_by(OtpChallenge.created_at))).scalars()
    )


# ---------------------------------------------------------------- storage and code rules


async def test_only_the_hmac_of_the_code_is_stored(
    client: AsyncClient, mailbox, test_db_session
) -> None:
    await register(client)
    code = last_code(mailbox, "asha@example.com", "verify_email")
    [row] = await challenges(test_db_session)
    assert row.code_hmac == otp.code_hmac(code)
    assert code not in row.code_hmac
    assert len(row.code_hmac) == 64
    assert row.purpose == OtpPurpose.SIGNUP_VERIFY
    assert row.max_attempts == 5


async def test_code_expires_after_ten_minutes(
    client: AsyncClient, mailbox, test_db_session
) -> None:
    await register(client)
    code = last_code(mailbox, "asha@example.com", "verify_email")
    [row] = await challenges(test_db_session)
    lifetime = row.expires_at.replace(tzinfo=UTC) - row.created_at.replace(tzinfo=UTC)
    assert abs(lifetime - timedelta(minutes=10)) < timedelta(seconds=1)
    row.expires_at = datetime.now(UTC) - timedelta(seconds=1)
    await test_db_session.commit()
    res = await client.post(
        "/v1/auth/verify-email", json={"email": "asha@example.com", "code": code}
    )
    assert res.status_code == 422
    assert res.json()["data"]["error_code"] == "INVALID_CODE"


async def test_five_wrong_attempts_invalidate_the_code(client: AsyncClient, mailbox) -> None:
    await register(client)
    code = last_code(mailbox, "asha@example.com", "verify_email")
    wrong = "000000" if code != "000000" else "111111"
    for _ in range(5):
        res = await client.post(
            "/v1/auth/verify-email", json={"email": "asha@example.com", "code": wrong}
        )
        assert res.status_code == 422
    # Even the right code no longer works
    res = await client.post(
        "/v1/auth/verify-email", json={"email": "asha@example.com", "code": code}
    )
    assert res.status_code == 422


async def test_code_is_single_use(client: AsyncClient, mailbox, no_cooldown) -> None:
    await register_verified(client, mailbox)
    await client.post("/v1/auth/forgot-password", json={"email": "asha@example.com"})
    code = last_code(mailbox, "asha@example.com", "reset_code")
    first = await client.post(
        "/v1/auth/reset-password/verify", json={"email": "asha@example.com", "code": code}
    )
    assert first.status_code == 200
    again = await client.post(
        "/v1/auth/reset-password/verify", json={"email": "asha@example.com", "code": code}
    )
    assert again.status_code == 422


async def test_new_code_invalidates_the_old_one(client: AsyncClient, mailbox, no_cooldown) -> None:
    await register(client)
    old = last_code(mailbox, "asha@example.com", "verify_email")
    res = await client.post(
        "/v1/auth/resend-code", json={"email": "asha@example.com", "purpose": "SIGNUP_VERIFY"}
    )
    assert res.status_code == 202
    new = last_code(mailbox, "asha@example.com", "verify_email")
    if old != new:
        bad = await client.post(
            "/v1/auth/verify-email", json={"email": "asha@example.com", "code": old}
        )
        assert bad.status_code == 422
    ok = await client.post("/v1/auth/verify-email", json={"email": "asha@example.com", "code": new})
    assert ok.status_code == 200


async def test_resend_cooldown(client: AsyncClient, mailbox) -> None:
    await register(client)
    res = await client.post(
        "/v1/auth/resend-code", json={"email": "asha@example.com", "purpose": "SIGNUP_VERIFY"}
    )
    assert res.status_code == 429
    assert int(res.headers["retry-after"]) <= 60
    # Same for an address with no account
    await client.post("/v1/auth/forgot-password", json={"email": "ghost@example.com"})
    again = await client.post("/v1/auth/forgot-password", json={"email": "ghost@example.com"})
    assert again.status_code == 429


async def test_hourly_send_limits_per_email_and_ip(
    client: AsyncClient, mailbox, no_cooldown, monkeypatch
) -> None:
    await register_verified(client, mailbox)
    sent_before = len(mailbox.outbox)
    codes = [
        (
            await client.post("/v1/auth/forgot-password", json={"email": "asha@example.com"})
        ).status_code
        for _ in range(5)
    ]
    # Registration already used one of the 5 sends for this address in this hour
    assert codes[:4] == [202, 202, 202, 202]
    assert codes[4] == 429
    assert len(mailbox.outbox) - sent_before == 4

    monkeypatch.setattr(get_settings(), "OTP_SENDS_PER_IP_PER_HOUR", 7)
    other = [
        (
            await client.post("/v1/auth/forgot-password", json={"email": f"x{i}@example.com"})
        ).status_code
        for i in range(3)
    ]
    assert 429 in other  # the IP has used up its hourly allowance


# ---------------------------------------------------------------- sign-up and login


async def test_unverified_login_blocked_then_allowed(client: AsyncClient, mailbox) -> None:
    assert (await register(client)).status_code == 202
    blocked = await login(client)
    assert blocked.status_code == 403
    assert blocked.json()["data"]["error_code"] == "EMAIL_NOT_VERIFIED"
    code = last_code(mailbox, "asha@example.com", "verify_email")
    assert (
        await client.post("/v1/auth/verify-email", json={"email": "asha@example.com", "code": code})
    ).status_code == 200
    assert (await login(client)).status_code == 200


async def test_no_code_at_ordinary_login(client: AsyncClient, mailbox) -> None:
    await register_verified(client, mailbox)
    before = len(mailbox.outbox)
    assert (await login(client)).status_code == 200
    assert len(mailbox.outbox) == before


# ---------------------------------------------------------------- enumeration safety


async def test_same_responses_for_known_and_unknown_emails(
    client: AsyncClient, mailbox, no_cooldown
) -> None:
    await register_verified(client, mailbox)

    def shape(res):
        body = res.json()
        return res.status_code, body["status"], body["data"]

    known = await client.post("/v1/auth/forgot-password", json={"email": "asha@example.com"})
    unknown = await client.post("/v1/auth/forgot-password", json={"email": "nobody@example.com"})
    assert shape(known) == shape(unknown)

    known_r = await client.post(
        "/v1/auth/resend-code", json={"email": "asha@example.com", "purpose": "SIGNUP_VERIFY"}
    )
    unknown_r = await client.post(
        "/v1/auth/resend-code", json={"email": "nobody@example.com", "purpose": "SIGNUP_VERIFY"}
    )
    assert shape(known_r) == shape(unknown_r)

    # Registering a taken address answers exactly like a new one
    taken = await register(client, "asha@example.com")
    fresh = await register(client, "fresh@example.com")
    assert shape(taken) == shape(fresh)
    assert [m.template for m in mailbox.outbox if m.to == "asha@example.com"][
        -1
    ] == "account_exists"
    assert "nobody@example.com" not in [m.to for m in mailbox.outbox]

    bad_known = await client.post(
        "/v1/auth/reset-password/verify", json={"email": "asha@example.com", "code": "123456"}
    )
    bad_unknown = await client.post(
        "/v1/auth/reset-password/verify", json={"email": "nobody@example.com", "code": "123456"}
    )
    assert shape(bad_known) == shape(bad_unknown)


# ---------------------------------------------------------------- password reset


async def test_reset_flow_end_to_end(
    client: AsyncClient, mailbox, test_db_session, no_cooldown
) -> None:
    await register_verified(client, mailbox)
    signed_in = await login(client)
    old_refresh = signed_in.cookies[REFRESH_COOKIE]
    user = (await test_db_session.execute(select(User))).scalar_one()
    user.failed_login_count = 3
    user.locked_until = datetime.now(UTC) + timedelta(minutes=5)
    await test_db_session.commit()

    assert (
        await client.post("/v1/auth/forgot-password", json={"email": "asha@example.com"})
    ).status_code == 202
    code = last_code(mailbox, "asha@example.com", "reset_code")
    verified = await client.post(
        "/v1/auth/reset-password/verify", json={"email": "asha@example.com", "code": code}
    )
    token = verified.json()["data"]["reset_token"]

    done = await client.post(
        "/v1/auth/reset-password", json={"reset_token": token, "new_password": NEW_PASSWORD}
    )
    assert done.status_code == 200

    # Every earlier session is signed out
    client.cookies.set(REFRESH_COOKIE, old_refresh, path="/v1/auth")
    assert (await client.post("/v1/auth/refresh", headers=CSRF)).status_code == 401
    # Lockout cleared; old password gone; new one works
    assert (await login(client, password=PASSWORD)).status_code == 401
    assert (await login(client, password=NEW_PASSWORD)).status_code == 200
    # Notification email
    assert mailbox.outbox[-1].template == "password_changed"
    assert mailbox.outbox[-1].to == "asha@example.com"


async def test_reset_token_expiry_and_reuse(
    client: AsyncClient, mailbox, test_db_session, no_cooldown
) -> None:
    await register_verified(client, mailbox)

    async def fresh_token() -> str:
        await client.post("/v1/auth/forgot-password", json={"email": "asha@example.com"})
        code = last_code(mailbox, "asha@example.com", "reset_code")
        res = await client.post(
            "/v1/auth/reset-password/verify", json={"email": "asha@example.com", "code": code}
        )
        return res.json()["data"]["reset_token"]

    token = await fresh_token()
    assert (
        await client.post(
            "/v1/auth/reset-password", json={"reset_token": token, "new_password": NEW_PASSWORD}
        )
    ).status_code == 200
    reuse = await client.post(
        "/v1/auth/reset-password",
        json={"reset_token": token, "new_password": "Third-Long-Secret-99"},
    )
    assert reuse.status_code == 422
    assert reuse.json()["data"]["error_code"] == "INVALID_RESET_TOKEN"

    token = await fresh_token()
    row = (
        await test_db_session.execute(
            select(OtpChallenge).where(
                OtpChallenge.reset_token_hash == tokens.hash_refresh_value(token)
            )
        )
    ).scalar_one()
    row.reset_expires_at = datetime.now(UTC) - timedelta(seconds=1)
    await test_db_session.commit()
    expired = await client.post(
        "/v1/auth/reset-password",
        json={"reset_token": token, "new_password": "Third-Long-Secret-99"},
    )
    assert expired.status_code == 422


async def test_password_policy_on_reset_keeps_the_token_usable(
    client: AsyncClient, mailbox, no_cooldown
) -> None:
    await register_verified(client, mailbox)
    await client.post("/v1/auth/forgot-password", json={"email": "asha@example.com"})
    code = last_code(mailbox, "asha@example.com", "reset_code")
    token = (
        await client.post(
            "/v1/auth/reset-password/verify", json={"email": "asha@example.com", "code": code}
        )
    ).json()["data"]["reset_token"]
    weak = await client.post(
        "/v1/auth/reset-password", json={"reset_token": token, "new_password": "password12345"}
    )
    assert weak.status_code == 422
    assert weak.json()["data"]["error_code"] == "WEAK_PASSWORD"
    strong = await client.post(
        "/v1/auth/reset-password", json={"reset_token": token, "new_password": NEW_PASSWORD}
    )
    assert strong.status_code == 200


async def test_reset_only_for_verified_accounts(client: AsyncClient, mailbox, no_cooldown) -> None:
    await register(client)  # not verified
    before = len(mailbox.outbox)
    assert (
        await client.post("/v1/auth/forgot-password", json={"email": "asha@example.com"})
    ).status_code == 202
    assert len(mailbox.outbox) == before


# ---------------------------------------------------------------- email and configuration


def test_templates_render_code_expiry_and_no_links() -> None:
    from app.services.email.templates import render

    msg = render("verify_email", "a@example.com", name="Asha <b>", code="123456", minutes="10")
    assert "123456" in msg.text and "123456" in msg.html
    assert "10 minutes" in msg.text
    assert "ignore this email" in msg.text
    assert "<b>" not in msg.html.split("Hello", 1)[1].split(",", 1)[0]  # name is escaped
    for template in ("verify_email", "reset_code", "password_changed", "account_exists"):
        rendered = render(
            template, "a@example.com", name="A", code="123456", minutes="10", when="now"
        )
        assert "http" not in rendered.html and "http" not in rendered.text
        assert "<img" not in rendered.html


def test_console_backend_refuses_production(monkeypatch: pytest.MonkeyPatch) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    with pytest.raises(EmailConfigError):
        ConsoleBackend()
    monkeypatch.setattr(settings, "EMAIL_BACKEND", "console")
    with pytest.raises(EmailConfigError):
        email_service.ensure_email_config()


def test_startup_fails_without_otp_pepper(monkeypatch: pytest.MonkeyPatch) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    monkeypatch.setattr(settings, "JWT_SECRET", "x" * 40)
    monkeypatch.setattr(settings, "EMAIL_BACKEND", "smtp")
    monkeypatch.setattr(settings, "OTP_PEPPER", "")
    with pytest.raises(tokens.AuthConfigError):
        tokens.ensure_auth_config()
    monkeypatch.setattr(settings, "OTP_PEPPER", "short")
    with pytest.raises(tokens.AuthConfigError):
        tokens.ensure_auth_config()


def test_send_failure_is_silent_and_logged_without_code(caplog: pytest.LogCaptureFixture) -> None:
    class Broken:
        def send(self, message):
            raise ConnectionError("smtp down")

    from app.services.email.templates import render

    email_service.set_email_backend(Broken())
    try:
        caplog.set_level(logging.WARNING)
        email_service.send_email(
            render("verify_email", "asha@example.com", name="A", code="654321", minutes="10")
        )
    finally:
        email_service.set_email_backend(None)
    assert "654321" not in caplog.text
    assert "asha@example.com" not in caplog.text
    assert "a***@example.com" in caplog.text


async def test_no_code_or_token_in_logs(client: AsyncClient, mailbox, caplog, no_cooldown) -> None:
    caplog.set_level(logging.DEBUG)
    await register_verified(client, mailbox)
    await client.post("/v1/auth/forgot-password", json={"email": "asha@example.com"})
    code = last_code(mailbox, "asha@example.com", "reset_code")
    token = (
        await client.post(
            "/v1/auth/reset-password/verify", json={"email": "asha@example.com", "code": code}
        )
    ).json()["data"]["reset_token"]
    await client.post(
        "/v1/auth/reset-password", json={"reset_token": token, "new_password": NEW_PASSWORD}
    )
    for message in mailbox.outbox:
        for found in CODE_RE.findall(message.text):
            assert found not in caplog.text
    for secret in (token, PASSWORD, NEW_PASSWORD):
        assert secret not in caplog.text


def test_file_backend_writes_json_and_refuses_production(monkeypatch, tmp_path) -> None:
    import json

    from app.services.email.service import FileBackend
    from app.services.email.templates import render

    settings = get_settings()
    monkeypatch.setattr(settings, "EMAIL_FILE_DIR", str(tmp_path))
    FileBackend().send(render("verify_email", "a@example.com", name="A", code="123456", minutes="10"))
    [written] = list(tmp_path.glob("*.json"))
    data = json.loads(written.read_text(encoding="utf-8"))
    assert data["to"] == "a@example.com" and data["template"] == "verify_email"
    assert "123456" in data["text"]

    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    with pytest.raises(EmailConfigError):
        FileBackend()
