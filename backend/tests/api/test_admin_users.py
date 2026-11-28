"""Admin user management (admin console Users page): access, safety rules, effects and audit."""

from __future__ import annotations

import pytest
from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.orm import sessionmaker

from app.core.config import get_settings
from tests.api.test_owner_isolation import (  # noqa: F401  (fixtures)
    CSRF,
    PASSWORD,
    _account,
    _counts_for,
    _user_a_data,
    client,
    db_file,
    no_llm_and_fast_bcrypt,
    sync_factory,
)
from tests.conftest import admin_auth_headers


@pytest.fixture(autouse=True)
def live_admin_check(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "ADMIN_LIVE_ROLE_CHECK", True)


def _id(factory: sessionmaker, email: str) -> str:
    with factory() as s:
        return s.scalar(text("SELECT id FROM users WHERE email = :e"), {"e": email})


def _sql(factory: sessionmaker, sql: str, **params) -> None:
    with factory() as s:
        s.execute(text(sql), params)
        s.commit()


async def _login(client: AsyncClient, email: str, password: str = PASSWORD):
    res = await client.post("/v1/auth/login", json={"email": email, "password": password})
    client.cookies.clear()
    return res


async def _admin(client: AsyncClient, factory: sessionmaker, email: str) -> dict[str, str]:
    await _account(client, email)
    _sql(factory, "UPDATE users SET role = 'ADMIN' WHERE email = :e", e=email)
    res = await _login(client, email)
    return {"Authorization": f"Bearer {res.json()['data']['access_token']}"}


async def test_only_admins_reach_user_management(client: AsyncClient, sync_factory) -> None:
    customer = await _account(client, "plain.user@example.com")
    assert (await client.get("/v1/admin/users")).status_code == 401
    assert (await client.get("/v1/admin/users", headers=customer)).status_code == 403
    admin = await _admin(client, sync_factory, "boss@example.com")
    res = await client.get("/v1/admin/users", headers=admin)
    assert res.status_code == 200
    data = res.json()["data"]
    assert data["summary"] == {"total": 2, "admins": 1, "disabled": 0, "unverified": 0}
    assert {u["email"] for u in data["items"]} == {"plain.user@example.com", "boss@example.com"}
    found = (await client.get("/v1/admin/users?q=plain", headers=admin)).json()["data"]
    assert [u["email"] for u in found["items"]] == ["plain.user@example.com"]
    admins = (await client.get("/v1/admin/users?role=ADMIN", headers=admin)).json()["data"]
    assert [u["email"] for u in admins["items"]] == ["boss@example.com"]


async def test_role_change_takes_effect_at_once(client: AsyncClient, sync_factory) -> None:
    admin = await _admin(client, sync_factory, "boss@example.com")
    await _account(client, "helper@example.com")
    helper_id = _id(sync_factory, "helper@example.com")

    promoted = await client.patch(f"/v1/admin/users/{helper_id}", json={"role": "ADMIN"}, headers=admin)
    assert promoted.status_code == 200 and promoted.json()["data"]["role"] == "ADMIN"
    helper_admin = {"Authorization": f"Bearer {(await _login(client, 'helper@example.com')).json()['data']['access_token']}"}
    assert (await client.get("/v1/admin/users", headers=helper_admin)).status_code == 200

    demoted = await client.patch(f"/v1/admin/users/{helper_id}", json={"role": "USER"}, headers=admin)
    assert demoted.status_code == 200
    # The helper's token still says ADMIN, but the live check refuses it immediately
    assert (await client.get("/v1/admin/users", headers=helper_admin)).status_code == 403

    detail = (await client.get(f"/v1/admin/users/{helper_id}", headers=admin)).json()["data"]
    changes = [a for a in detail["activity"] if a["event"] == "ADMIN_ROLE_CHANGE"]
    assert [c["change"] for c in changes] == ["ADMIN -> USER", "USER -> ADMIN"]
    assert all(c["by"] == "boss@example.com" for c in changes)


async def test_admins_cannot_act_on_themselves(client: AsyncClient, sync_factory) -> None:
    admin = await _admin(client, sync_factory, "boss@example.com")
    me = _id(sync_factory, "boss@example.com")
    for method, url, body in [
        ("PATCH", f"/v1/admin/users/{me}", {"role": "USER"}),
        ("PATCH", f"/v1/admin/users/{me}", {"is_active": False}),
        ("DELETE", f"/v1/admin/users/{me}", {"confirm_email": "boss@example.com"}),
    ]:
        res = await client.request(method, url, json=body, headers=admin)
        assert res.status_code == 409 and res.json()["data"]["error_code"] == "SELF_ACTION", res.text


async def test_last_active_admin_is_protected(client: AsyncClient, sync_factory, monkeypatch) -> None:
    """Even if a request somehow came from outside the admin list (live check off here), the
    only active admin can't be demoted, disabled or deleted."""
    await _admin(client, sync_factory, "only.admin@example.com")
    only = _id(sync_factory, "only.admin@example.com")
    monkeypatch.setattr(get_settings(), "ADMIN_LIVE_ROLE_CHECK", False)
    outsider = admin_auth_headers("not-a-real-admin")
    for method, url, body in [
        ("PATCH", f"/v1/admin/users/{only}", {"role": "USER"}),
        ("PATCH", f"/v1/admin/users/{only}", {"is_active": False}),
        ("DELETE", f"/v1/admin/users/{only}", {"confirm_email": "only.admin@example.com"}),
    ]:
        res = await client.request(method, url, json=body, headers=outsider)
        assert res.status_code == 409 and res.json()["data"]["error_code"] == "LAST_ADMIN", res.text


async def test_disable_ends_sessions_and_enable_restores(client: AsyncClient, sync_factory) -> None:
    admin = await _admin(client, sync_factory, "boss@example.com")
    await _account(client, "member@example.com")
    member = _id(sync_factory, "member@example.com")
    signed_in = await client.post("/v1/auth/login", json={"email": "member@example.com", "password": PASSWORD})
    cookie = signed_in.cookies.get("regintel_refresh")
    client.cookies.clear()

    assert (await client.patch(f"/v1/admin/users/{member}", json={"is_active": False}, headers=admin)).status_code == 200
    client.cookies.set("regintel_refresh", cookie, domain="localhost", path="/v1/auth")
    assert (await client.post("/v1/auth/refresh", headers=CSRF)).status_code == 401
    client.cookies.clear()
    assert (await _login(client, "member@example.com")).status_code == 401

    assert (await client.patch(f"/v1/admin/users/{member}", json={"is_active": True}, headers=admin)).status_code == 200
    assert (await _login(client, "member@example.com")).status_code == 200


async def test_unlock_sign_out_verify_and_send_code(client: AsyncClient, sync_factory) -> None:
    from app.services.email.service import get_email_backend

    admin = await _admin(client, sync_factory, "boss@example.com")
    await _account(client, "locked@example.com")
    locked = _id(sync_factory, "locked@example.com")
    for _ in range(5):
        await _login(client, "locked@example.com", "Wrong-Password-999")
    assert (await _login(client, "locked@example.com")).status_code == 401
    row = (await client.get(f"/v1/admin/users/{locked}", headers=admin)).json()["data"]
    assert row["locked"] is True
    assert (await client.post(f"/v1/admin/users/{locked}/unlock", headers=admin)).json()["data"]["locked"] is False
    assert (await _login(client, "locked@example.com")).status_code == 200

    out = await client.post(f"/v1/admin/users/{locked}/sign-out", headers=admin)
    assert out.status_code == 200 and out.json()["data"]["active_sessions"] == 0

    res = await client.post("/v1/auth/register", json={"email": "late@example.com", "password": PASSWORD})
    assert res.status_code == 202
    late = _id(sync_factory, "late@example.com")
    assert (await _login(client, "late@example.com")).status_code == 403  # not verified yet
    _sql(sync_factory, "UPDATE rate_limits SET window_start = '2000-01-01 00:00:00' WHERE key LIKE 'otp:cooldown:%'")
    before = len(get_email_backend().outbox)
    sent = await client.post(f"/v1/admin/users/{late}/send-code", headers=admin)
    assert sent.status_code == 200 and len(get_email_backend().outbox) == before + 1
    verified = await client.post(f"/v1/admin/users/{late}/verify-email", headers=admin)
    assert verified.json()["data"]["email_verified"] is True
    assert (await _login(client, "late@example.com")).status_code == 200
    again = await client.post(f"/v1/admin/users/{late}/send-code", headers=admin)
    assert again.status_code == 409


async def test_delete_removes_the_account_and_its_data(client: AsyncClient, sync_factory) -> None:
    admin = await _admin(client, sync_factory, "boss@example.com")
    leaver_headers = await _account(client, "leaver@example.com")
    await _user_a_data(client, leaver_headers)
    leaver = _id(sync_factory, "leaver@example.com")
    assert _counts_for(sync_factory, leaver)["portfolio"] == 1

    wrong = await client.request("DELETE", f"/v1/admin/users/{leaver}", json={"confirm_email": "someone@else.com"}, headers=admin)
    assert wrong.status_code == 422
    ok = await client.request("DELETE", f"/v1/admin/users/{leaver}", json={"confirm_email": "LEAVER@example.com"}, headers=admin)
    assert ok.status_code == 200, ok.text
    assert all(n == 0 for n in _counts_for(sync_factory, leaver).values())
    assert (await client.get(f"/v1/admin/users/{leaver}", headers=admin)).status_code == 404
    assert (await _login(client, "leaver@example.com")).status_code == 401
    with sync_factory() as s:
        by = s.scalar(text("SELECT detail FROM auth_events WHERE event = 'ACCOUNT_DELETE' AND outcome = 'OK'"))
    assert _id(sync_factory, "boss@example.com") in str(by)
