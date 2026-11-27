"""Per-user data isolation (AUTH-5).

- User B can never read, change, export, delete or debrief user A's portfolio data, or touch A's
  chats: every attempt answers 404 (never 403) and A's rows are unchanged.
- The owner filter sits inside the queries themselves (owner-scoped session), not only in
  route guards.
- Every signed-in route that serves per-user data uses the owner-scoped session; a new route
  that does not fails test_every_per_user_route_uses_the_owner_scope.
- Deleting an account removes every row it owns, with the append-only ledger triggers in place.

All data lives in a temporary SQLite file (foreign keys on); the real database is never used.
"""

from __future__ import annotations

import re
from collections.abc import AsyncGenerator, Generator
from datetime import date
from decimal import Decimal

import pytest
from fastapi.routing import APIRoute
from httpx import ASGITransport, AsyncClient
from sqlalchemy import create_engine, event, func, select, text, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import Session, sessionmaker

from app.api import deps_auth
from app.core.config import get_settings
from app.db.base import Base
from app.db.owner_scope import scope_session
from app.db.session import get_db_session, get_sync_db
from app.main import app
from app.models.chat import ChatMessage, ChatSession
from app.models.instruments import Instrument
from app.models.market import PriceBar
from app.models.portfolio import (
    Holding,
    LedgerEntry,
    Order,
    OrderDecisionSnapshot,
    Portfolio,
    SessionDebrief,
)
from app.services.auth import passwords
from app.services.auth.ownership import OWNED_TABLES

PASSWORD = "Correct-Horse-Battery-7"
CSRF = {"X-Requested-With": "XMLHttpRequest"}

# Same SQLite triggers as migrations 0013 and 0024 (the test schema comes from the models)
TRIGGERS = [
    """CREATE TRIGGER trg_no_delete_ledger_entry BEFORE DELETE ON ledger_entry
       WHEN EXISTS (SELECT 1 FROM portfolio WHERE portfolio_id = OLD.portfolio_id)
       BEGIN SELECT RAISE(ABORT, 'ledger_entry is append-only: DELETE operation is prohibited'); END""",
]


def _append_only_triggers(conn) -> None:
    for table, message in (
        ("ledger_entry", "ledger_entry is append-only: UPDATE operation is prohibited"),
        ("order_decision_snapshot", "order_decision_snapshot is immutable: UPDATE operation is prohibited"),
    ):
        cols = [r[1] for r in conn.exec_driver_sql(f'PRAGMA table_info("{table}")') if r[1] != "owner_user_id"]
        locked = ", ".join(f'"{c}"' for c in cols)
        conn.exec_driver_sql(
            f'CREATE TRIGGER trg_no_update_{table} BEFORE UPDATE OF {locked} ON "{table}" '
            f"BEGIN SELECT RAISE(ABORT, '{message}'); END"
        )
        conn.exec_driver_sql(
            f'CREATE TRIGGER trg_owner_once_{table} BEFORE UPDATE OF owner_user_id ON "{table}" '
            f"WHEN OLD.owner_user_id IS NOT NULL BEGIN SELECT RAISE(ABORT, 'owner set once'); END"
        )


@pytest.fixture(autouse=True)
def no_llm_and_fast_bcrypt(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(passwords, "BCRYPT_ROUNDS", 4)
    settings = get_settings()
    monkeypatch.setattr(settings, "GROQ_API_KEY", "")
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "")


@pytest.fixture
def db_file(tmp_path) -> str:
    return str(tmp_path / "isolation.db").replace("\\", "/")


@pytest.fixture
def sync_factory(db_file: str) -> Generator[sessionmaker, None, None]:
    engine = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False})

    @event.listens_for(engine, "connect")
    def _fk_on(dbapi_conn, _):
        dbapi_conn.execute("PRAGMA foreign_keys = ON")

    Base.metadata.create_all(engine)
    with engine.begin() as conn:
        for sql in TRIGGERS:
            conn.exec_driver_sql(sql)
        _append_only_triggers(conn)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    _seed_market(factory)
    yield factory
    engine.dispose()


def _seed_market(factory: sessionmaker) -> None:
    with factory() as s:
        s.add(Instrument(instrument_id="inst-rel", symbol="RELIANCE", name="Reliance", isin="INE002A01018", exchange="NSE", is_active=True))
        s.add(Instrument(instrument_id="inst-nifty", symbol="NIFTY 50", name="Nifty 50", isin="IN9999NIFTY0", exchange="NSE", is_active=True))
        for i, (inst, d, px) in enumerate(
            [
                ("inst-rel", date(2024, 11, 1), "2500"),
                ("inst-rel", date(2024, 11, 4), "2550"),
                ("inst-nifty", date(2024, 11, 1), "24000"),
                ("inst-nifty", date(2024, 11, 4), "24100"),
            ]
        ):
            p = Decimal(px)
            s.add(PriceBar(bar_id=f"b{i}", instrument_id=inst, trade_date=d, open=p, high=p, low=p, close=p, source="NSE"))
        s.commit()


@pytest.fixture
async def client(db_file: str, sync_factory: sessionmaker) -> AsyncGenerator[AsyncClient, None]:
    async_engine = create_async_engine(f"sqlite+aiosqlite:///{db_file}")

    @event.listens_for(async_engine.sync_engine, "connect")
    def _fk_on(dbapi_conn, _):
        dbapi_conn.execute("PRAGMA foreign_keys = ON")

    async_factory = async_sessionmaker(async_engine, expire_on_commit=False)

    async def override_async() -> AsyncGenerator[AsyncSession, None]:
        async with async_factory() as s:
            yield s

    def override_sync() -> Generator[Session, None, None]:
        with sync_factory() as s:
            yield s

    app.dependency_overrides[get_db_session] = override_async
    app.dependency_overrides[get_sync_db] = override_sync
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://localhost") as c:
        yield c
    app.dependency_overrides.clear()
    await async_engine.dispose()


async def _account(client: AsyncClient, email: str) -> dict[str, str]:
    from app.services.email.service import get_email_backend

    res = await client.post("/v1/auth/register", json={"email": email, "password": PASSWORD})
    assert res.status_code == 202, res.text
    mail = [m for m in get_email_backend().outbox if m.to == email and m.template == "verify_email"][-1]
    code = re.search(r"\b(\d{6})\b", mail.text).group(1)
    assert (await client.post("/v1/auth/verify-email", json={"email": email, "code": code})).status_code == 200
    login = await client.post("/v1/auth/login", json={"email": email, "password": PASSWORD})
    assert login.status_code == 200, login.text
    client.cookies.clear()
    return {"Authorization": f"Bearer {login.json()['data']['access_token']}"}


async def _user_a_data(client: AsyncClient, a: dict[str, str]) -> dict[str, str]:
    """User A: a portfolio with an order (ledger, holding, snapshot), a debrief and a chat."""
    pid = (await client.post("/v1/portfolios", json={}, headers=a)).json()["data"]["portfolio_id"]
    order = await client.post(
        f"/v1/portfolios/{pid}/orders",
        json={
            "client_order_id": "a-1",
            "symbol": "RELIANCE",
            "side": "BUY",
            "quantity": 10,
            "as_of_date": "2024-11-01",
            "reasons": ["Learning"],
        },
        headers=a,
    )
    assert order.status_code in (200, 201), order.text
    debrief = await client.post(f"/v1/portfolios/{pid}/debrief", json={}, headers=a)
    assert debrief.status_code == 200, debrief.text
    chat = await client.post("/v1/terms/chat", json={"message": "What is a P/E ratio?"}, headers=a)
    assert chat.status_code == 200, chat.text
    sid = chat.json()["data"]["session_id"]
    detail = (await client.get(f"/v1/terms/chat/sessions/{sid}", headers=a)).json()["data"]
    mid = [m for m in detail["messages"] if m["role"] == "assistant"][0]["id"]
    debriefs = (await client.get(f"/v1/portfolios/{pid}/debriefs", headers=a)).json()["data"]
    return {"pid": pid, "sid": sid, "mid": mid, "did": debriefs[0]["debrief_id"]}


def _owned_counts(factory: sessionmaker) -> dict[str, int]:
    with factory() as s:
        return {
            t: s.execute(text(f'SELECT COUNT(*) FROM "{t}" WHERE "{c}" IS NOT NULL')).scalar_one()
            for t, c in OWNED_TABLES.items()
        }


async def test_user_b_cannot_reach_user_a_data(client: AsyncClient, sync_factory: sessionmaker) -> None:
    a = await _account(client, "owner.a@example.com")
    b = await _account(client, "owner.b@example.com")
    ids = await _user_a_data(client, a)
    pid, sid, mid, did = ids["pid"], ids["sid"], ids["mid"], ids["did"]
    before = _owned_counts(sync_factory)
    assert all(before[t] > 0 for t in ("portfolio", "order", "ledger_entry", "holding", "order_decision_snapshot", "session_debrief", "chat_session", "chat_message"))

    order_body = {"client_order_id": "b-1", "symbol": "RELIANCE", "side": "BUY", "quantity": 1, "as_of_date": "2024-11-01"}
    attempts = [
        ("GET", f"/v1/portfolios/{pid}", None),
        ("GET", f"/v1/portfolios/{pid}/orders", None),
        ("POST", f"/v1/portfolios/{pid}/orders", order_body),
        ("POST", f"/v1/portfolios/{pid}/orders/preview", order_body),
        ("GET", f"/v1/portfolios/{pid}/analytics", None),
        ("GET", f"/v1/portfolios/{pid}/equity-curve", None),
        ("GET", f"/v1/portfolios/{pid}/behaviour", None),
        ("GET", f"/v1/portfolios/{pid}/attribution", None),
        ("GET", f"/v1/portfolios/{pid}/decisions", None),
        ("GET", f"/v1/portfolios/{pid}/export?format=pack", None),
        ("GET", f"/v1/portfolios/{pid}/export?format=ledger", None),
        ("POST", f"/v1/portfolios/{pid}/debrief", {}),
        ("GET", f"/v1/portfolios/{pid}/debriefs", None),
        ("DELETE", f"/v1/portfolios/{pid}/debriefs/{did}", None),
        ("GET", f"/v1/portfolios/{pid}/goals", None),
        ("GET", f"/v1/portfolios/{pid}/stress-test", None),
        ("GET", f"/v1/portfolios/{pid}/report", None),
        ("GET", f"/v1/portfolios/{pid}/report?format=html", None),
        ("DELETE", f"/v1/portfolios/{pid}", None),
        ("GET", f"/v1/terms/chat/sessions/{sid}", None),
        ("PATCH", f"/v1/terms/chat/sessions/{sid}", {"title": "mine now"}),
        ("DELETE", f"/v1/terms/chat/sessions/{sid}", None),
        ("POST", f"/v1/terms/chat/messages/{mid}/feedback", {"helpful": False}),
    ]
    for method, url, body in attempts:
        res = await client.request(method, url, json=body, headers=b)
        assert res.status_code == 404, f"{method} {url} -> {res.status_code} {res.text[:200]}"

    # Lists show B nothing of A's; "delete all my chats" removes none of A's
    assert (await client.get("/v1/portfolios", headers=b)).json()["data"] == []
    assert (await client.get("/v1/terms/chat/sessions", headers=b)).json()["data"] == []
    assert (await client.delete("/v1/terms/chat/sessions", headers=b)).json()["data"]["deleted_count"] == 0
    # Continuing A's chat by id starts a new conversation for B instead
    cont = await client.post("/v1/terms/chat", json={"message": "hello", "session_id": sid}, headers=b)
    assert cont.json()["data"]["session_id"] != sid

    after = _owned_counts(sync_factory)
    for table in ("portfolio", "order", "ledger_entry", "holding", "order_decision_snapshot", "session_debrief"):
        assert after[table] == before[table], table
    with sync_factory() as s:
        a_session = s.get(ChatSession, sid)
        assert a_session is not None and a_session.title != "mine now"
        assert "feedback" not in (s.get(ChatMessage, mid).content_json or {})

    # A still sees everything
    assert (await client.get(f"/v1/portfolios/{pid}", headers=a)).status_code == 200
    assert len((await client.get(f"/v1/portfolios/{pid}/debriefs", headers=a)).json()["data"]) == 1


async def test_owner_filter_is_inside_the_query(client: AsyncClient, sync_factory: sessionmaker) -> None:
    """With B's scope on the session, A's rows are invisible to plain ORM queries and immune to
    ORM updates and deletes, wherever in the code they are made."""
    a = await _account(client, "scope.a@example.com")
    b = await _account(client, "scope.b@example.com")
    ids = await _user_a_data(client, a)
    with sync_factory() as s:
        b_id = s.scalar(text("SELECT id FROM users WHERE email = 'scope.b@example.com'"))
    del b

    with sync_factory() as s:
        scope_session(s, b_id)
        for model in (Portfolio, Order, LedgerEntry, Holding, OrderDecisionSnapshot, SessionDebrief, ChatSession, ChatMessage):
            assert s.scalar(select(func.count()).select_from(model)) == 0, model.__name__
        assert s.get(Portfolio, ids["pid"]) is None
        assert s.execute(update(ChatSession).values(title="hijack")).rowcount == 0
        assert s.execute(update(Portfolio).values(cash=0)).rowcount == 0
        s.commit()
    with sync_factory() as s:
        assert s.get(ChatSession, ids["sid"]).title != "hijack"
        assert s.get(Portfolio, ids["pid"]).cash > 0


async def test_append_only_rows_keep_their_owner(client: AsyncClient, sync_factory: sessionmaker) -> None:
    a = await _account(client, "ledger.a@example.com")
    await _user_a_data(client, a)
    with sync_factory() as s:
        with pytest.raises(Exception, match="append-only"):
            s.execute(text("UPDATE ledger_entry SET cash_delta = 0"))
        s.rollback()
        with pytest.raises(Exception, match="owner set once"):
            s.execute(text("UPDATE ledger_entry SET owner_user_id = NULL"))
        s.rollback()


async def test_account_deletion_removes_everything_owned(client: AsyncClient, sync_factory: sessionmaker) -> None:
    a = await _account(client, "leaving.a@example.com")
    b = await _account(client, "staying.b@example.com")
    await _user_a_data(client, a)
    await _user_a_data(client, b)
    with sync_factory() as s:
        a_id = s.scalar(text("SELECT id FROM users WHERE email = 'leaving.a@example.com'"))
        b_id = s.scalar(text("SELECT id FROM users WHERE email = 'staying.b@example.com'"))
    req = await client.post("/v1/ingestion-requests", json={"company_id": "c1", "notes": "please"}, headers=a)
    b_before = {t: n for t, n in _counts_for(sync_factory, b_id).items()}

    res = await client.request("DELETE", "/v1/auth/me", json={"password": PASSWORD}, headers={**a, **CSRF})
    assert res.status_code == 200, res.text

    assert all(n == 0 for n in _counts_for(sync_factory, a_id).values()), _counts_for(sync_factory, a_id)
    assert _counts_for(sync_factory, b_id) == b_before
    del req


def _counts_for(factory: sessionmaker, user_id: str) -> dict[str, int]:
    with factory() as s:
        return {
            t: s.execute(text(f'SELECT COUNT(*) FROM "{t}" WHERE "{c}" = :u'), {"u": user_id}).scalar_one()
            for t, c in OWNED_TABLES.items()
        }


# ---------------------------------------------------------------- route enumeration

# Signed-in routes that do not serve per-user rows, and why
NOT_PER_USER = {
    ("GET", "/v1/auth/me"): "the account itself, looked up by the token's user id",
    ("PATCH", "/v1/auth/me"): "the account itself",
    ("DELETE", "/v1/auth/me"): "the account itself; deletes by owner id",
    ("POST", "/v1/auth/change-password"): "the account itself",
    ("POST", "/v1/chat/query"): "filing Q&A over public filings; stores nothing per user",
    ("POST", "/v1/compare/summary"): "AI summary of public market data",
    ("GET", "/v1/instruments/{instrument_id}/summary"): "AI summary of public market data",
    ("POST", "/v1/terms/explain"): "term explanation; stores nothing per user",
    ("GET", "/v1/portfolios/quote/lookup"): "public price lookup",
    ("POST", "/v1/ingestion-requests"): "create only; the requester id comes from the token",
}


def _routes():
    for r in app.routes:
        if isinstance(r, APIRoute):
            yield r.path, r.methods, r.dependant
        elif hasattr(r, "effective_route_contexts"):
            for ctx in r.effective_route_contexts():
                yield ctx.path, ctx.methods, ctx.dependant


def _calls(dep) -> set:
    out = set()
    for d in dep.dependencies:
        out.add(d.call)
        out |= _calls(d)
    return out


def test_every_per_user_route_uses_the_owner_scope() -> None:
    missing = []
    seen = 0
    for path, methods, dependant in _routes():
        calls = _calls(dependant)
        if deps_auth.require_user not in calls or deps_auth.require_admin in calls:
            continue
        for method in methods:
            seen += 1
            if (method, path) in NOT_PER_USER:
                continue
            if deps_auth.owned_sync_db not in calls:
                missing.append(f"{method} {path}")
    assert seen > 25
    assert not missing, f"Per-user routes without the owner-scoped session: {missing}"


# ---------------------------------------------------------------- AI limits (database-backed)


async def test_per_user_chat_and_debrief_caps(client: AsyncClient, monkeypatch: pytest.MonkeyPatch) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "CHAT_PER_USER_PER_HOUR", 1)
    monkeypatch.setattr(settings, "DEBRIEF_PER_USER_PER_HOUR", 1)
    a = await _account(client, "caps.a@example.com")
    b = await _account(client, "caps.b@example.com")

    assert (await client.post("/v1/terms/chat", json={"message": "What is EPS?"}, headers=a)).status_code == 200
    over = await client.post("/v1/terms/chat", json={"message": "What is ROE?"}, headers=a)
    assert over.status_code == 429
    assert "1 chat messages this hour" in over.json()["data"]["message"]
    assert int(over.headers["Retry-After"]) > 0
    # Another user has their own allowance
    assert (await client.post("/v1/terms/chat", json={"message": "What is EPS?"}, headers=b)).status_code == 200

    pid = (await client.post("/v1/portfolios", json={}, headers=a)).json()["data"]["portfolio_id"]
    assert (await client.post(f"/v1/portfolios/{pid}/debrief", json={}, headers=a)).status_code == 200
    over = await client.post(f"/v1/portfolios/{pid}/debrief", json={}, headers=a)
    assert over.status_code == 429
    assert "AI debriefs this hour" in over.json()["data"]["message"]


async def test_global_ai_cap_applies_to_everyone(client: AsyncClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "AI_GLOBAL_PER_HOUR", 1)
    a = await _account(client, "global.a@example.com")
    b = await _account(client, "global.b@example.com")
    assert (await client.post("/v1/terms/chat", json={"message": "What is EPS?"}, headers=a)).status_code == 200
    over = await client.post("/v1/terms/chat", json={"message": "What is EPS?"}, headers=b)
    assert over.status_code == 429
    assert "for all users" in over.json()["data"]["message"]
