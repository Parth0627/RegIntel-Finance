"""Authentication flows: accounts, tokens, refresh rotation, CSRF, CORS, ownership, deletion."""

import logging
import pathlib
import re
from collections.abc import AsyncGenerator, Generator
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import create_engine, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.v1.auth import REFRESH_COOKIE
from app.core.config import get_settings
from app.db.base import Base
from app.db.session import get_db_session, get_sync_db
from app.main import app
from app.models.auth import AuthEvent, RefreshToken, User
from app.models.chat import ChatMessage, ChatSession
from app.models.portfolio import Portfolio
from app.services.auth import passwords, tokens

PASSWORD = "Correct-Horse-Battery-7"
CSRF = {"X-Requested-With": "XMLHttpRequest"}


@pytest.fixture(autouse=True)
def fast_bcrypt(monkeypatch: pytest.MonkeyPatch) -> None:
    """bcrypt cost 4 keeps the suite fast; the production cost (12) is checked separately."""
    monkeypatch.setattr(passwords, "BCRYPT_ROUNDS", 4)


@pytest.fixture
def sync_session() -> Generator[Session, None, None]:
    """In-memory database for routes that use the synchronous session (portfolios, terms)."""
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    with factory() as session:
        yield session
    engine.dispose()


@pytest.fixture
async def client(
    test_db_session: AsyncSession, sync_session: Session
) -> AsyncGenerator[AsyncClient, None]:
    async def override_async() -> AsyncGenerator[AsyncSession, None]:
        yield test_db_session

    def override_sync() -> Generator[Session, None, None]:
        yield sync_session

    app.dependency_overrides[get_db_session] = override_async
    app.dependency_overrides[get_sync_db] = override_sync
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://localhost") as c:
        yield c
    app.dependency_overrides.clear()


async def register(
    client: AsyncClient, email: str = "asha@example.com", password: str = PASSWORD
) -> dict:
    """Registers and verifies an account through its emailed code."""
    from app.services.email.service import get_email_backend

    res = await client.post(
        "/v1/auth/register", json={"email": email, "password": password, "display_name": "Asha"}
    )
    assert res.status_code == 202, res.text
    box = get_email_backend()
    message = [m for m in box.outbox if m.to == email.lower() and m.template == "verify_email"][-1]
    code = re.search(r"\b(\d{6})\b", message.text).group(1)
    verified = await client.post("/v1/auth/verify-email", json={"email": email, "code": code})
    assert verified.status_code == 200, verified.text
    return res.json()["data"]


async def login(client: AsyncClient, email: str = "asha@example.com", password: str = PASSWORD):
    return await client.post("/v1/auth/login", json={"email": email, "password": password})


def bearer(res) -> dict[str, str]:
    return {"Authorization": f"Bearer {res.json()['data']['access_token']}"}


# ---------------------------------------------------------------- accounts


async def test_register_login_and_me(client: AsyncClient) -> None:
    data = await register(client, email="Asha@Example.COM")
    assert data["verification_required"] is True

    res = await login(client, email="ASHA@example.com")
    assert res.status_code == 200
    assert REFRESH_COOKIE in res.cookies
    me = await client.get("/v1/auth/me", headers=bearer(res))
    assert me.json()["data"]["user"]["email"] == "asha@example.com"

    patched = await client.patch(
        "/v1/auth/me", json={"display_name": "Asha K"}, headers=bearer(res)
    )
    assert patched.json()["data"]["user"]["display_name"] == "Asha K"


async def test_refresh_cookie_flags(client: AsyncClient) -> None:
    await register(client)
    res = await login(client)
    header = res.headers["set-cookie"].lower()
    assert "httponly" in header
    assert "samesite=lax" in header
    assert "path=/v1/auth" in header
    assert "secure" not in header  # localhost


@pytest.mark.parametrize(
    "password,reason",
    [
        ("short1!", "at least"),
        ("x" * 73, "at most"),
        ("password12345", "too common"),
        ("Qwertyuiop", "too common"),
        ("asha-loves-markets", "email name"),
    ],
)
async def test_password_policy(client: AsyncClient, password: str, reason: str) -> None:
    res = await client.post(
        "/v1/auth/register", json={"email": "asha@example.com", "password": password}
    )
    assert res.status_code == 422
    assert reason in res.json()["data"]["message"]


def test_production_bcrypt_cost_is_12() -> None:
    # Read from the source: the autouse fixture lowers the cost for speed during tests
    source = pathlib.Path(passwords.__file__).read_text(encoding="utf-8")
    assert any(line.strip() == "BCRYPT_ROUNDS = 12" for line in source.splitlines())


async def test_duplicate_email_gets_the_same_response(
    client: AsyncClient, mailbox, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "OTP_RESEND_COOLDOWN_SECONDS", 0)
    await register(client)
    res = await client.post(
        "/v1/auth/register", json={"email": "ASHA@example.com", "password": PASSWORD}
    )
    assert res.status_code == 202
    assert mailbox.outbox[-1].template == "account_exists"


async def test_unknown_email_and_wrong_password_look_the_same(client: AsyncClient) -> None:
    await register(client)
    unknown = await login(client, email="nobody@example.com")
    wrong = await login(client, password="Wrong-Password-123")
    assert unknown.status_code == wrong.status_code == 401
    assert unknown.json()["data"] == wrong.json()["data"]
    assert unknown.json()["data"]["message"] == "Invalid email or password."


async def test_lockout_after_five_failures_and_unlock(
    client: AsyncClient, test_db_session: AsyncSession
) -> None:
    await register(client)
    for _ in range(5):
        assert (await login(client, password="Wrong-Password-123")).status_code == 401
    # Locked: even the right password fails, with the same generic message
    locked = await login(client)
    assert locked.status_code == 401
    assert locked.json()["data"]["message"] == "Invalid email or password."

    user = (await test_db_session.execute(select(User))).scalar_one()
    user.locked_until = datetime.now(UTC) - timedelta(seconds=1)
    await test_db_session.commit()
    assert (await login(client)).status_code == 200


# ---------------------------------------------------------------- tokens


async def test_refresh_rotates_and_requires_csrf_header(client: AsyncClient) -> None:
    await register(client)
    first = await login(client)
    old_cookie = first.cookies[REFRESH_COOKIE]

    no_header = await client.post("/v1/auth/refresh")
    assert no_header.status_code == 403
    assert no_header.json()["data"]["error_code"] == "CSRF_HEADER_REQUIRED"

    rotated = await client.post("/v1/auth/refresh", headers=CSRF)
    assert rotated.status_code == 200
    assert rotated.cookies[REFRESH_COOKIE] != old_cookie
    me = await client.get("/v1/auth/me", headers=bearer(rotated))
    assert me.status_code == 200


async def test_concurrent_refresh_within_grace_window(client: AsyncClient) -> None:
    await register(client)
    first = await login(client)
    old = first.cookies[REFRESH_COOKIE]
    assert (await client.post("/v1/auth/refresh", headers=CSRF)).status_code == 200

    # A second tab sends the old cookie a moment later: allowed, and the cookie is left alone
    client.cookies.set(REFRESH_COOKIE, old, path="/v1/auth")
    second = await client.post("/v1/auth/refresh", headers=CSRF)
    assert second.status_code == 200
    assert "set-cookie" not in second.headers


async def test_reuse_after_grace_window_revokes_the_family(
    client: AsyncClient, test_db_session: AsyncSession
) -> None:
    await register(client)
    first = await login(client)
    old = first.cookies[REFRESH_COOKIE]
    rotated = await client.post("/v1/auth/refresh", headers=CSRF)
    newest = rotated.cookies[REFRESH_COOKIE]

    row = (
        await test_db_session.execute(
            select(RefreshToken).where(RefreshToken.token_hash == tokens.hash_refresh_value(old))
        )
    ).scalar_one()
    row.revoked_at = datetime.now(UTC) - timedelta(seconds=30)
    await test_db_session.commit()

    client.cookies.set(REFRESH_COOKIE, old, path="/v1/auth")
    assert (await client.post("/v1/auth/refresh", headers=CSRF)).status_code == 401
    # The newest token of the family is revoked too
    client.cookies.set(REFRESH_COOKIE, newest, path="/v1/auth")
    assert (await client.post("/v1/auth/refresh", headers=CSRF)).status_code == 401
    events = (await test_db_session.execute(select(AuthEvent.outcome))).scalars().all()
    assert "REUSE_DETECTED" in events


async def test_logout_revokes_and_needs_csrf_header(client: AsyncClient) -> None:
    await register(client)
    await login(client)
    assert (await client.post("/v1/auth/logout")).status_code == 403
    out = await client.post("/v1/auth/logout", headers=CSRF)
    assert out.status_code == 200
    assert (await client.post("/v1/auth/refresh", headers=CSRF)).status_code == 401


async def test_expired_forged_and_wrong_secret_tokens(client: AsyncClient) -> None:
    past = datetime.now(UTC) - timedelta(hours=1)
    expired, _ = tokens.create_access_token("someone", "USER", now=past)
    res = await client.get("/v1/auth/me", headers={"Authorization": f"Bearer {expired}"})
    assert res.status_code == 401
    assert res.json()["data"]["error_code"] == "TOKEN_EXPIRED"

    now = int(datetime.now(UTC).timestamp())
    claims = {
        "sub": "someone",
        "role": "ADMIN",
        "iat": now,
        "exp": now + 600,
        "jti": "x",
        "typ": "access",
    }
    forged = jwt.encode(claims, "a-completely-different-secret-value-123456", algorithm="HS256")
    res = await client.get("/v1/admin/coverage", headers={"Authorization": f"Bearer {forged}"})
    assert res.status_code == 401
    assert res.json()["data"]["error_code"] == "INVALID_TOKEN"

    unsigned = jwt.encode(claims, key=None, algorithm="none")
    assert (
        await client.get("/v1/admin/coverage", headers={"Authorization": f"Bearer {unsigned}"})
    ).status_code == 401


async def test_change_password_revokes_other_sessions(client: AsyncClient) -> None:
    await register(client)
    first = await login(client)
    other_device = first.cookies[REFRESH_COOKIE]
    changed = await client.post(
        "/v1/auth/change-password",
        json={"current_password": PASSWORD, "new_password": "Brand-New-Secret-42"},
        headers=bearer(first),
    )
    assert changed.status_code == 200
    client.cookies.set(REFRESH_COOKIE, other_device, path="/v1/auth")
    assert (await client.post("/v1/auth/refresh", headers=CSRF)).status_code == 401
    assert (await login(client)).status_code == 401
    assert (await login(client, password="Brand-New-Secret-42")).status_code == 200


# ---------------------------------------------------------------- ownership and deletion


async def test_portfolios_are_private_to_their_owner(client: AsyncClient) -> None:
    await register(client, email="a@example.com")
    await register(client, email="b@example.com")
    a = bearer(await login(client, email="a@example.com"))
    b = bearer(await login(client, email="b@example.com"))

    created = await client.post("/v1/portfolios", json={}, headers=a)
    assert created.status_code == 201, created.text
    pid = created.json()["data"]["portfolio_id"]

    assert (await client.get(f"/v1/portfolios/{pid}", headers=a)).status_code == 200
    assert (await client.get(f"/v1/portfolios/{pid}", headers=b)).status_code == 404
    assert (await client.get(f"/v1/portfolios/{pid}")).status_code == 401
    assert [
        p["portfolio_id"] for p in (await client.get("/v1/portfolios", headers=b)).json()["data"]
    ] == []


async def test_chat_sessions_are_private_to_their_owner(
    client: AsyncClient, sync_session: Session
) -> None:
    await register(client, email="a@example.com")
    await register(client, email="b@example.com")
    a_login = await login(client, email="a@example.com")
    a_id = a_login.json()["data"]["user"]["id"]
    b = bearer(await login(client, email="b@example.com"))

    sync_session.add(ChatSession(id="sess-a", user_id=a_id, owner_user_id=a_id, title="Mine"))
    sync_session.add(
        ChatMessage(id="msg-a", session_id="sess-a", role="assistant", content_json={})
    )
    sync_session.commit()

    assert (
        await client.get("/v1/terms/chat/sessions/sess-a", headers=bearer(a_login))
    ).status_code == 200
    assert (await client.get("/v1/terms/chat/sessions/sess-a", headers=b)).status_code == 404
    assert (await client.delete("/v1/terms/chat/sessions/sess-a", headers=b)).status_code == 404
    fb = await client.post(
        "/v1/terms/chat/messages/msg-a/feedback", json={"helpful": False}, headers=b
    )
    assert fb.status_code == 404
    assert (await client.get("/v1/terms/chat/sessions", headers=b)).json()["data"] == []


async def test_delete_account_removes_owned_data(
    client: AsyncClient, test_db_session: AsyncSession, sync_session: Session
) -> None:
    await register(client)
    res = await login(client)
    user_id = res.json()["data"]["user"]["id"]
    headers = bearer(res)

    # Owned data lives in the account's tables (the async session sees the same rows here)
    test_db_session.add(Portfolio(owner_session_id=f"user-{user_id}", owner_user_id=user_id))
    test_db_session.add(
        ChatSession(id="sess-del", user_id=user_id, owner_user_id=user_id, title="x")
    )
    test_db_session.add(
        ChatMessage(id="msg-del", session_id="sess-del", role="user", content_json={})
    )
    await test_db_session.commit()

    wrong = await client.request(
        "DELETE", "/v1/auth/me", json={"password": "Wrong-Password-123"}, headers=headers
    )
    assert wrong.status_code == 401
    deleted = await client.request(
        "DELETE", "/v1/auth/me", json={"password": PASSWORD}, headers=headers
    )
    assert deleted.status_code == 200
    assert deleted.json()["data"]["removed"] == {"portfolios": 1, "chat_sessions": 1}

    for model in (User, Portfolio, ChatSession, ChatMessage, RefreshToken):
        assert (await test_db_session.execute(select(model))).scalars().all() == [], model.__name__
    assert (await login(client)).status_code == 401


# ---------------------------------------------------------------- platform rules


async def test_cors_allows_only_configured_origins(client: AsyncClient) -> None:
    allowed = await client.options(
        "/v1/auth/login",
        headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "POST"},
    )
    assert allowed.headers.get("access-control-allow-origin") == "http://localhost:5173"
    assert allowed.headers.get("access-control-allow-credentials") == "true"

    evil = await client.options(
        "/v1/auth/login",
        headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "POST"},
    )
    assert evil.headers.get("access-control-allow-origin") is None
    simple = await client.get("/v1/market/status", headers={"Origin": "https://evil.example"})
    assert simple.headers.get("access-control-allow-origin") not in ("*", "https://evil.example")


def test_startup_refuses_without_jwt_secret_outside_development(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    monkeypatch.setattr(settings, "JWT_SECRET", "")
    with pytest.raises(tokens.AuthConfigError):
        tokens.ensure_auth_config()
    monkeypatch.setattr(settings, "JWT_SECRET", "too-short")
    with pytest.raises(tokens.AuthConfigError):
        tokens.ensure_auth_config()
    monkeypatch.setattr(settings, "JWT_SECRET", "x" * 40)
    monkeypatch.setattr(settings, "OTP_PEPPER", "y" * 40)
    monkeypatch.setattr(settings, "EMAIL_BACKEND", "smtp")
    tokens.ensure_auth_config()


async def test_login_rate_limit(client: AsyncClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "RATE_LOGIN_PER_IP_PER_MIN", 3)
    await register(client)
    codes = [(await login(client, password="Wrong-Password-123")).status_code for _ in range(4)]
    assert codes[:3] == [401, 401, 401]
    assert codes[3] == 429
    limited = await login(client)
    assert limited.status_code == 429
    assert int(limited.headers["retry-after"]) > 0


async def test_ai_routes_are_rate_limited_per_user(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "RATE_AI_PER_USER_PER_HOUR", 1)
    await register(client)
    headers = bearer(await login(client))
    first = await client.post("/v1/terms/explain", json={"term": "pe"}, headers=headers)
    assert first.status_code != 429
    second = await client.post("/v1/terms/explain", json={"term": "pe"}, headers=headers)
    assert second.status_code == 429


async def test_no_secrets_in_logs_or_audit_events(
    client: AsyncClient, test_db_session: AsyncSession, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    await register(client)
    res = await login(client)
    access = res.json()["data"]["access_token"]
    refresh_value = res.cookies[REFRESH_COOKIE]
    await login(client, password="Wrong-Password-123")
    await client.post("/v1/auth/refresh", headers=CSRF)

    for secret in (PASSWORD, "Wrong-Password-123", access, refresh_value):
        assert secret not in caplog.text
    details = (await test_db_session.execute(select(AuthEvent.detail))).scalars().all()
    stored = repr(details)
    for secret in (PASSWORD, access, refresh_value):
        assert secret not in stored
    hashes = (await test_db_session.execute(select(RefreshToken.token_hash))).scalars().all()
    assert refresh_value not in hashes
