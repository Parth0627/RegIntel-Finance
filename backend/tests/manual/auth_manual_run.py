"""Runs the auth rows of docs/REGINTEL_MANUAL_TEST_PLAN.md against an isolated test API.

- Copies data/regintel.db into a temporary folder (read-only SQLite backup of the original),
  migrates the copy and seeds an admin with a random password kept only in memory.
- Starts the API on 127.0.0.1:8002 with the file email backend, random JWT and OTP secrets
  and blank LLM keys (no LLM is ever called).
- Runs every row, prints PASS / FAIL with a short note, writes the result table to
  docs/manual-runs/auth5-<date>.md, stops the API and deletes the temporary folder.

Never prints a password, token or code.

Usage (from backend/):  PYTHONPATH=. ../.venv/Scripts/python.exe tests/manual/auth_manual_run.py
"""

from __future__ import annotations

import base64
import concurrent.futures
import json
import os
import re
import secrets
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
import jwt

BACKEND = Path(__file__).resolve().parents[2]
REPO = BACKEND.parent
PORT = 8002
BASE = f"http://127.0.0.1:{PORT}"
CSRF = {"X-Requested-With": "XMLHttpRequest"}
PASSWORD = "Quiet-Lantern-Harbour-42"
CHAT_CAP = 4
LOGIN_CAP = 80

results: list[tuple[str, bool, str]] = []
secrets_seen: list[str] = []  # passwords, tokens and codes used; the log must contain none


def record(row_id: str, ok: bool, note: str = "") -> None:
    results.append((row_id, ok, note))
    print(f"{'PASS' if ok else 'FAIL'}  {row_id:<10} {note}")


def check(row_id: str, fn) -> None:
    try:
        note = fn() or ""
        record(row_id, True, note)
    except AssertionError as exc:
        record(row_id, False, str(exc)[:200])
    except Exception as exc:  # noqa: BLE001
        record(row_id, False, f"{type(exc).__name__}: {str(exc)[:180]}")


class Env:
    def __init__(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="regintel-auth-manual-"))
        self.db = (self.tmp / "regintel.db").as_posix()
        self.mail = self.tmp / "mail"
        self.mail.mkdir()
        self.log = self.tmp / "api.log"
        self.jwt_secret = secrets.token_hex(48)
        self.admin_email = "admin.manual@example.com"
        self.admin_password = "Adm-" + secrets.token_urlsafe(14)
        secrets_seen.append(self.admin_password)
        self.env = {
            **os.environ,
            "PYTHONPATH": ".",
            "ENVIRONMENT": "test",
            "DATABASE_URL": f"sqlite+aiosqlite:///{self.db}",
            "DATABASE_SYNC_URL": f"sqlite:///{self.db}",
            "JWT_SECRET": self.jwt_secret,
            "OTP_PEPPER": secrets.token_hex(32),
            "EMAIL_BACKEND": "file",
            "EMAIL_FILE_DIR": str(self.mail),
            "AUTH_COOKIE_SECURE": "false",
            "CORS_ALLOWED_ORIGINS": "http://localhost:5173,http://127.0.0.1:5173",
            "SEED_ADMIN_EMAIL": self.admin_email,
            "SEED_ADMIN_PASSWORD": self.admin_password,
            "GROQ_API_KEY": "",
            "GEMINI_API_KEY": "",
            "M3_LLM_PARAPHRASE_ENABLED": "false",
            "RATE_LOGIN_PER_IP_PER_MIN": str(LOGIN_CAP),
            "RATE_REGISTER_PER_IP_PER_HOUR": "500",
            "OTP_SENDS_PER_IP_PER_HOUR": "500",
            "OTP_SENDS_PER_EMAIL_PER_HOUR": "50",
            "CHAT_PER_USER_PER_HOUR": str(CHAT_CAP),
        }
        self.proc: subprocess.Popen | None = None

    def start(self) -> None:
        src = sqlite3.connect(f"file:{(REPO / 'data' / 'regintel.db').as_posix()}?mode=ro", uri=True)
        dst = sqlite3.connect(self.db)
        src.backup(dst)
        dst.close()
        src.close()
        py = sys.executable
        for args in (["-m", "alembic", "upgrade", "head"], ["-m", "app.scripts.seed_users"]):
            r = subprocess.run([py, *args], cwd=BACKEND, env=self.env, capture_output=True, text=True)
            if r.returncode != 0:
                raise SystemExit(f"setup failed: {args}\n{r.stderr[-2000:]}")
        self.proc = subprocess.Popen(
            [py, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(PORT)],
            cwd=BACKEND,
            env=self.env,
            stdout=open(self.log, "w"),
            stderr=subprocess.STDOUT,
        )
        for _ in range(120):
            try:
                if httpx.get(f"{BASE}/v1/health", timeout=2).status_code < 500:
                    return
            except httpx.HTTPError:
                pass
            time.sleep(0.5)
        raise SystemExit("API did not start")

    def stop(self) -> None:
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(10)
            except subprocess.TimeoutExpired:
                self.proc.kill()

    def sql(self, query: str, params: tuple = ()) -> list[tuple]:
        conn = sqlite3.connect(self.db)
        try:
            rows = conn.execute(query, params).fetchall()
            conn.commit()
            return rows
        finally:
            conn.close()

    def mails_to(self, to: str, template: str | None = None) -> list[dict]:
        out = []
        for f in sorted(self.mail.glob("*.json")):
            m = json.loads(f.read_text(encoding="utf-8"))
            if m["to"] == to and (template is None or m["template"] == template):
                out.append(m)
        return out

    def code(self, to: str, template: str, after: int = 0) -> str:
        for _ in range(40):
            mails = self.mails_to(to, template)
            if len(mails) > after:
                code = re.search(r"\b(\d{6})\b", mails[-1]["text"]).group(1)
                secrets_seen.append(code)
                return code
            time.sleep(0.25)
        raise AssertionError(f"no {template} email arrived")

    def expire_codes(self, email: str) -> None:
        past = (datetime.now(UTC) - timedelta(hours=1)).strftime("%Y-%m-%d %H:%M:%S.%f")
        self.sql(
            "UPDATE otp_challenges SET expires_at = ?, created_at = ? WHERE user_id = (SELECT id FROM users WHERE email = ?)",
            (past, past, email),
        )
        self.clear_cooldowns()

    def clear_cooldowns(self) -> None:
        """Move every resend cooldown into the past (test environment only)."""
        past = (datetime.now(UTC) - timedelta(hours=1)).strftime("%Y-%m-%d %H:%M:%S.%f")
        self.sql("UPDATE rate_limits SET window_start = ? WHERE key LIKE 'otp:cooldown:%'", (past,))


E = Env()
_counter = 0


def new_email(tag: str) -> str:
    global _counter
    _counter += 1
    return f"{tag}.{_counter}.{int(time.time())}@example.com"


def client() -> httpx.Client:
    return httpx.Client(base_url=BASE, timeout=30)


def register(c: httpx.Client, email: str, password: str = PASSWORD, **extra) -> httpx.Response:
    return c.post("/v1/auth/register", json={"email": email, "password": password, **extra})


def verified_account(email: str, password: str = PASSWORD) -> None:
    with client() as c:
        assert register(c, email, password).status_code == 202
        code = E.code(email, "verify_email")
        assert c.post("/v1/auth/verify-email", json={"email": email, "code": code}).status_code == 200


def sign_in(c: httpx.Client, email: str, password: str = PASSWORD) -> dict[str, str]:
    r = c.post("/v1/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, f"login {r.status_code}"
    token = r.json()["data"]["access_token"]
    secrets_seen.append(token)
    return {"Authorization": f"Bearer {token}"}


def refresh(c: httpx.Client) -> httpx.Response:
    r = c.post("/v1/auth/refresh", headers=CSRF)
    if r.status_code == 200:
        secrets_seen.append(r.json()["data"]["access_token"])
    return r


def data_msg(r: httpx.Response) -> str:
    try:
        return r.json()["data"]["message"]
    except Exception:  # noqa: BLE001
        return r.text[:120]


def portfolio_with_order(c: httpx.Client, h: dict[str, str]) -> tuple[str, str]:
    """A portfolio with one filled BUY on a real instrument and date from the database copy."""
    sym, day = E.sql(
        "SELECT i.symbol, MAX(p.trade_date) FROM price_bar p JOIN instrument i ON i.instrument_id = p.instrument_id "
        "WHERE p.source != 'demo-seed' GROUP BY i.symbol ORDER BY COUNT(*) DESC LIMIT 1"
    )[0]
    day = str(day)[:10]
    pid = c.post("/v1/portfolios", json={}, headers=h).json()["data"]["portfolio_id"]
    body = {"client_order_id": f"o-{secrets.token_hex(4)}", "symbol": sym, "side": "BUY", "quantity": 2, "as_of_date": day}
    r = c.post(f"/v1/portfolios/{pid}/orders", json=body, headers=h)
    assert r.status_code in (200, 201), f"order {r.status_code} {data_msg(r)}"
    return pid, sym


# ---------------------------------------------------------------------------- rows


def run_rows() -> None:
    # AUTH-J01..J04, AUTH-X01
    j_email = new_email("journey")
    jc = client()

    def j01():
        r = register(jc, j_email)
        assert r.status_code == 202, r.status_code
        assert len(E.mails_to(j_email, "verify_email")) == 1 or E.code(j_email, "verify_email")
        return "202, one verification email"

    def j02():
        code = E.code(j_email, "verify_email")
        r = jc.post("/v1/auth/verify-email", json={"email": j_email, "code": code})
        assert r.status_code == 200, r.status_code
        return "verified"

    state: dict = {}

    def j03():
        r = jc.post("/v1/auth/login", json={"email": j_email, "password": PASSWORD})
        assert r.status_code == 200
        state["h"] = {"Authorization": f"Bearer {r.json()['data']['access_token']}"}
        secrets_seen.append(r.json()["data"]["access_token"])
        cookie = r.headers.get("set-cookie", "")
        assert "httponly" in cookie.lower() and "path=/v1/auth" in cookie.lower(), cookie
        state["cookie_header"] = cookie
        return "token + HttpOnly refresh cookie"

    def j04():
        r = jc.get("/v1/auth/me", headers=state["h"])
        u = r.json()["data"]["user"]
        assert r.status_code == 200 and u["email"] == j_email and u["role"] == "USER"
        state["uid"] = u["id"]
        return "role USER"

    check("AUTH-J01", j01)
    check("AUTH-J02", j02)
    check("AUTH-J03", j03)
    check("AUTH-J04", j04)
    check("AUTH-X01", lambda: "register, right code, sign-in all succeed" if all(
        ok for rid, ok, _ in results if rid in ("AUTH-J01", "AUTH-J02", "AUTH-J03")) else (_ for _ in ()).throw(AssertionError("an earlier step failed")))

    def j16():
        jar = httpx.Cookies()
        for name, value in jc.cookies.items():
            jar.set(name, value, domain="127.0.0.1", path="/v1/auth")
        with httpx.Client(base_url=BASE, cookies=jar, timeout=30) as fresh:
            r = refresh(fresh)
            assert r.status_code == 200, r.status_code
            new_cookie = fresh.cookies.get("regintel_refresh")
        jc.cookies.set("regintel_refresh", new_cookie, domain="127.0.0.1", path="/v1/auth")
        return "a new client with only the cookie gets a fresh token"

    check("AUTH-J16", j16)

    def j05():
        old = jc.cookies.get("regintel_refresh")
        r = refresh(jc)
        assert r.status_code == 200
        new = jc.cookies.get("regintel_refresh")
        assert new and new != old, "cookie not rotated"
        time.sleep(11)  # past the 10 s reuse grace
        with httpx.Client(base_url=BASE, timeout=30) as replay:
            replay.cookies.set("regintel_refresh", old, domain="127.0.0.1", path="/v1/auth")
            assert refresh(replay).status_code == 401, "old cookie accepted"
        with httpx.Client(base_url=BASE, timeout=30) as latest:
            latest.cookies.set("regintel_refresh", new, domain="127.0.0.1", path="/v1/auth")
            assert refresh(latest).status_code == 401, "family not revoked"
        return "rotated; replay after grace revoked the family"

    check("AUTH-J05", j05)

    def j06():
        with client() as c:
            sign_in(c, j_email)
            assert c.post("/v1/auth/logout", headers=CSRF).status_code in (200, 204)
            assert refresh(c).status_code == 401
        return "refresh after logout 401"

    check("AUTH-J06", j06)

    def j07():
        with client() as c:
            a = c.post("/v1/auth/login", json={"email": j_email, "password": "Wrong-Password-123"})
            b = c.post("/v1/auth/login", json={"email": new_email("nobody"), "password": "Wrong-Password-123"})
        assert a.status_code == b.status_code == 401 and data_msg(a) == data_msg(b)
        return "same 401 message"

    check("AUTH-J07", j07)

    def j08():
        email = new_email("lock")
        verified_account(email)
        with client() as c:
            for _ in range(5):
                c.post("/v1/auth/login", json={"email": email, "password": "Wrong-Password-123"})
            r = c.post("/v1/auth/login", json={"email": email, "password": PASSWORD})
        assert r.status_code == 401, r.status_code
        return "right password refused while locked"

    check("AUTH-J08", j08)

    # Reset journey (J09, J10, J11, X07)
    r_email = new_email("reset")
    verified_account(r_email)
    new_pw = "Meadow-Orbit-Quiet-77"
    tabs = [client(), client()]
    for t in tabs:
        sign_in(t, r_email)

    def j09():
        before = len(E.mails_to(r_email, "reset_code"))
        E.clear_cooldowns()  # the sign-up code moments ago started this address's 60 s cooldown
        with client() as c:
            r = c.post("/v1/auth/forgot-password", json={"email": r_email})
        assert r.status_code == 202, f"forgot {r.status_code}"
        state["reset_msg"] = data_msg(r)
        E.code(r_email, "reset_code", before)
        return "202; reset email sent"

    def j10():
        code = E.code(r_email, "reset_code")
        with client() as c:
            v = c.post("/v1/auth/reset-password/verify", json={"email": r_email, "code": code})
            assert v.status_code == 200, v.status_code
            token = v.json()["data"]["reset_token"]
            secrets_seen.append(token)
            r = c.post("/v1/auth/reset-password", json={"reset_token": token, "new_password": new_pw})
        assert r.status_code == 200, r.status_code
        secrets_seen.append(new_pw)
        return "reset token used; password changed"

    def j11():
        with client() as c:
            old = c.post("/v1/auth/login", json={"email": r_email, "password": PASSWORD})
            new = c.post("/v1/auth/login", json={"email": r_email, "password": new_pw})
        assert old.status_code == 401 and new.status_code == 200
        return "old 401, new 200"

    def x07():
        assert all(refresh(t).status_code == 401 for t in tabs)
        return "both earlier sessions signed out"

    check("AUTH-J09", j09)
    check("AUTH-J10", j10)
    check("AUTH-J11", j11)
    check("AUTH-X07", x07)

    def x06():
        with client() as c:
            unknown = new_email("ghost")
            r = c.post("/v1/auth/forgot-password", json={"email": unknown})
        time.sleep(1)
        assert r.status_code == 202 and data_msg(r) == state["reset_msg"]
        assert not E.mails_to(unknown)
        return "same message, no email sent"

    check("AUTH-X06", x06)

    def j12():
        email = new_email("change")
        verified_account(email)
        other = client()
        sign_in(other, email)
        with client() as c:
            h = sign_in(c, email)
            r = c.post("/v1/auth/change-password", json={"current_password": PASSWORD, "new_password": "Brand-New-Pass-991"}, headers=h)
            assert r.status_code == 200 and r.json()["data"]["access_token"], r.status_code
        assert refresh(other).status_code == 401
        return "new tokens; other session revoked"

    check("AUTH-J12", j12)

    def j13():
        r = jc.patch("/v1/auth/me", json={"display_name": "Manual Tester"}, headers=state["h"])
        me = jc.get("/v1/auth/me", headers=state["h"]).json()["data"]["user"]
        assert r.status_code == 200 and me["display_name"] == "Manual Tester"
        return "saved"

    check("AUTH-J13", j13)

    def j15():
        now = datetime.now(UTC)
        token = jwt.encode(
            {"sub": state["uid"], "role": "USER", "typ": "access", "iat": now - timedelta(hours=1), "exp": now - timedelta(minutes=1), "jti": "x"},
            E.jwt_secret,
            algorithm="HS256",
        )
        r = jc.get("/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 401 and r.json()["data"]["error_code"] == "TOKEN_EXPIRED"
        return "401 TOKEN_EXPIRED"

    check("AUTH-J15", j15)

    # Roles
    cust_email = new_email("cust")
    verified_account(cust_email)
    cc = client()
    ch = sign_in(cc, cust_email)
    ac = client()

    def rol01():
        email = new_email("wannabe")
        with client() as c:
            register(c, email, role="ADMIN")
            code = E.code(email, "verify_email")
            c.post("/v1/auth/verify-email", json={"email": email, "code": code})
            h = sign_in(c, email)
            role = c.get("/v1/auth/me", headers=h).json()["data"]["user"]["role"]
        assert role == "USER", role
        return "role USER"

    check("ROL-01", rol01)
    results.append(("AUTH-X09", results[-1][1], "same check as ROL-01: " + results[-1][2]))
    print(f"{'PASS' if results[-1][1] else 'FAIL'}  AUTH-X09   {results[-1][2]}")
    check("ROL-02", lambda: (cc.get("/v1/admin/coverage", headers=ch).status_code == 403 or (_ for _ in ()).throw(AssertionError("not 403"))) and "403")
    check("ROL-03", lambda: (cc.get("/v1/admin/coverage").status_code == 401 or (_ for _ in ()).throw(AssertionError("not 401"))) and "401")

    def rol04():
        h = sign_in(ac, E.admin_email, E.admin_password)
        state["ah"] = h
        assert ac.get("/v1/admin/coverage", headers=h).status_code == 200
        return "200"

    check("ROL-04", rol04)

    def rol05():
        forged = jwt.encode({"sub": state["uid"], "role": "ADMIN", "typ": "access", "exp": datetime.now(UTC) + timedelta(minutes=5), "jti": "f"}, "not-the-secret-" * 4, algorithm="HS256")
        assert cc.get("/v1/admin/coverage", headers={"Authorization": f"Bearer {forged}"}).status_code == 401
        return "401"

    check("ROL-05", rol05)

    def rol06():
        header, payload, sig = ch["Authorization"].split(" ")[1].split(".")
        claims = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
        claims["role"] = "ADMIN"
        tampered = base64.urlsafe_b64encode(json.dumps(claims).encode()).decode().rstrip("=")
        r = cc.get("/v1/admin/coverage", headers={"Authorization": f"Bearer {header}.{tampered}.{sig}"})
        assert r.status_code == 401, r.status_code
        return "401"

    check("ROL-06", rol06)
    check("ROL-07", lambda: (cc.get("/v1/review/items", headers=ch).status_code == 403 or (_ for _ in ()).throw(AssertionError("not 403"))) and "403")
    check("ROL-08", lambda: (ac.get("/v1/auth/me", headers=state["ah"]).json()["data"]["user"]["role"] == "ADMIN" or (_ for _ in ()).throw(AssertionError("not ADMIN"))) and "ADMIN")

    def rol09():
        pid, _ = portfolio_with_order(cc, ch)
        state["cust_pid"] = pid
        assert ac.get(f"/v1/portfolios/{pid}", headers=state["ah"]).status_code == 404
        return "admin gets 404 for a customer's portfolio"

    check("ROL-09", rol09)

    def rol10():
        with client() as c:
            assert c.get("/v1/health").status_code == 200 and c.get("/v1/companies").status_code == 200
        return "200 without a token"

    check("ROL-10", rol10)

    # Security
    def sec01():
        with client() as c:
            sign_in(c, cust_email)
            r = c.post("/v1/auth/refresh")
        assert r.status_code == 403, r.status_code
        return "403 without X-Requested-With"

    check("SEC-01", sec01)

    def preflight(origin: str) -> httpx.Response:
        with client() as c:
            return c.options("/v1/auth/refresh", headers={"Origin": origin, "Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "x-requested-with"})

    check("SEC-02", lambda: ("access-control-allow-origin" not in preflight("https://evil.example").headers or (_ for _ in ()).throw(AssertionError("origin allowed"))) and "no allow-origin header")

    def sec03():
        r = preflight("http://localhost:5173")
        assert r.headers.get("access-control-allow-origin") == "http://localhost:5173"
        assert r.headers.get("access-control-allow-credentials") == "true"
        return "origin echoed with credentials"

    check("SEC-03", sec03)

    def sec04():
        email = new_email("policy")
        codes = []
        with client() as c:
            for pw in ("short1!", "password123456", f"{email.split('@')[0]}-Extra-99"):
                r = register(c, email, pw)
                codes.append((r.status_code, r.json()["data"].get("error_code")))
        assert all(s == 422 and code == "WEAK_PASSWORD" for s, code in codes), codes
        return "short, common and email-name passwords refused"

    check("SEC-04", sec04)

    def sec05():
        E.clear_cooldowns()
        with client() as c:
            fresh = register(c, new_email("fresh"))
            dup = register(c, cust_email)
        assert fresh.status_code == dup.status_code == 202, (fresh.status_code, dup.status_code)
        assert data_msg(fresh) == data_msg(dup), "messages differ"
        return "identical 202 for an existing email"

    check("SEC-05", sec05)

    def wrong_codes(email: str, right: str) -> list[int]:
        wrong = "000000" if right != "000000" else "111111"
        with client() as c:
            statuses = [c.post("/v1/auth/verify-email", json={"email": email, "code": wrong}).status_code for _ in range(5)]
            statuses.append(c.post("/v1/auth/verify-email", json={"email": email, "code": right}).status_code)
        return statuses

    def x02():
        email = new_email("wrong5")
        with client() as c:
            register(c, email)
        right = E.code(email, "verify_email")
        statuses = wrong_codes(email, right)
        assert statuses[:5] == [400] * 5 or all(s >= 400 for s in statuses[:5]), statuses
        assert statuses[5] >= 400, "right code accepted after 5 wrong ones"
        return f"5 wrong refused; right code then refused ({statuses[5]})"

    check("AUTH-X02", x02)
    results.append(("SEC-06", results[-1][1], "same check as AUTH-X02: " + results[-1][2]))
    print(f"{'PASS' if results[-1][1] else 'FAIL'}  SEC-06     {results[-1][2]}")

    def x03():
        email = new_email("expired")
        with client() as c:
            register(c, email)
            code = E.code(email, "verify_email")
            E.expire_codes(email)
            r = c.post("/v1/auth/verify-email", json={"email": email, "code": code})
            assert r.status_code >= 400, "expired code accepted"
            before = len(E.mails_to(email, "verify_email"))
            resent = c.post("/v1/auth/resend-code", json={"email": email, "purpose": "SIGNUP_VERIFY"})
            assert resent.status_code == 202, f"resend {resent.status_code}"
            fresh = E.code(email, "verify_email", before)
            assert c.post("/v1/auth/verify-email", json={"email": email, "code": fresh}).status_code == 200
        return "expired refused; resent code works"

    check("AUTH-X03", x03)
    results.append(("SEC-07", results[-1][1], "same check as AUTH-X03: " + results[-1][2]))
    print(f"{'PASS' if results[-1][1] else 'FAIL'}  SEC-07     {results[-1][2]}")

    def x04():
        email = new_email("resend")
        with client() as c:
            register(c, email)
            r = c.post("/v1/auth/resend-code", json={"email": email, "purpose": "SIGNUP_VERIFY"})
        assert r.status_code == 429 and int(r.headers.get("Retry-After", "0")) > 0, r.status_code
        return f"429, Retry-After {r.headers.get('Retry-After')}s"

    check("AUTH-X04", x04)
    results.append(("SEC-08", results[-1][1], "same check as AUTH-X04: " + results[-1][2]))
    print(f"{'PASS' if results[-1][1] else 'FAIL'}  SEC-08     {results[-1][2]}")

    def x05():
        email = new_email("unverified")
        with client() as c:
            register(c, email)
            r = c.post("/v1/auth/login", json={"email": email, "password": PASSWORD})
        assert r.status_code == 403 and r.json()["data"]["error_code"] == "EMAIL_NOT_VERIFIED", r.status_code
        return "403 EMAIL_NOT_VERIFIED"

    check("AUTH-X05", x05)
    results.append(("SEC-09", results[-1][1], "same check as AUTH-X05: " + results[-1][2]))
    print(f"{'PASS' if results[-1][1] else 'FAIL'}  SEC-09     {results[-1][2]}")

    def sec12():
        c = state["cookie_header"].lower()
        assert "httponly" in c and "samesite=lax" in c and "path=/v1/auth" in c, c
        return "HttpOnly; SameSite=Lax; Path=/v1/auth"

    check("SEC-12", sec12)

    # Cross-user access
    b_email = new_email("intruder")
    verified_account(b_email)
    bc = client()
    bh = sign_in(bc, b_email)

    def sec13():
        pid = state["cust_pid"]
        before = E.sql("SELECT cash FROM portfolio WHERE portfolio_id = ?", (pid,))
        body = {"client_order_id": "b-x", "symbol": "TCS", "side": "BUY", "quantity": 1, "as_of_date": "2025-01-02"}
        calls = [
            ("GET", f"/v1/portfolios/{pid}", None), ("POST", f"/v1/portfolios/{pid}/orders", body),
            ("POST", f"/v1/portfolios/{pid}/orders/preview", body), ("GET", f"/v1/portfolios/{pid}/export?format=ledger", None),
            ("POST", f"/v1/portfolios/{pid}/debrief", {}), ("GET", f"/v1/portfolios/{pid}/decisions", None),
            ("GET", f"/v1/portfolios/{pid}/report", None), ("DELETE", f"/v1/portfolios/{pid}", None),
        ]
        codes = [bc.request(m, u, json=b, headers=bh).status_code for m, u, b in calls]
        assert codes == [404] * len(codes), codes
        assert E.sql("SELECT cash FROM portfolio WHERE portfolio_id = ?", (pid,)) == before
        return f"{len(codes)} attempts, all 404; data unchanged"

    check("SEC-13", sec13)

    def sec14():
        chat = cc.post("/v1/terms/chat", json={"message": "What is a dividend?"}, headers=ch)
        assert chat.status_code == 200, chat.status_code
        sid = chat.json()["data"]["session_id"]
        detail = cc.get(f"/v1/terms/chat/sessions/{sid}", headers=ch).json()["data"]
        mid = [m for m in detail["messages"] if m["role"] == "assistant"][0]["id"]
        codes = [
            bc.get(f"/v1/terms/chat/sessions/{sid}", headers=bh).status_code,
            bc.patch(f"/v1/terms/chat/sessions/{sid}", json={"title": "taken"}, headers=bh).status_code,
            bc.delete(f"/v1/terms/chat/sessions/{sid}", headers=bh).status_code,
            bc.post(f"/v1/terms/chat/messages/{mid}/feedback", json={"helpful": False}, headers=bh).status_code,
        ]
        assert codes == [404] * 4, codes
        assert cc.get(f"/v1/terms/chat/sessions/{sid}", headers=ch).json()["data"]["title"] != "taken"
        return "read, rename, delete, rate: all 404"

    check("SEC-14", sec14)

    def sec15():
        r = bc.post("/v1/portfolios", json={"owner_session_id": "victim", "owner_user_id": state["uid"]}, headers=bh)
        pid = r.json()["data"]["portfolio_id"]
        owner = E.sql("SELECT owner_user_id FROM portfolio WHERE portfolio_id = ?", (pid,))[0][0]
        b_id = E.sql("SELECT id FROM users WHERE email = ?", (b_email,))[0][0]
        chat = bc.post("/v1/terms/chat", json={"message": "What is EBITDA?", "user_id": state["uid"]}, headers=bh)
        sid = chat.json()["data"]["session_id"]
        chat_owner = E.sql("SELECT owner_user_id FROM chat_session WHERE id = ?", (sid,))[0][0]
        assert owner == b_id and chat_owner == b_id
        return "portfolio and chat owned by the signed-in account"

    check("SEC-15", sec15)

    def sec16():
        email = new_email("chatcap")
        verified_account(email)
        with client() as c:
            h = sign_in(c, email)
            statuses = [c.post("/v1/terms/chat", json={"message": "What is EPS?"}, headers=h) for _ in range(CHAT_CAP + 1)]
        last = statuses[-1]
        assert [s.status_code for s in statuses[:CHAT_CAP]] == [200] * CHAT_CAP, [s.status_code for s in statuses]
        assert last.status_code == 429 and "chat messages this hour" in data_msg(last)
        return f'429: "{data_msg(last)}"'

    check("SEC-16", sec16)

    def m4api05():
        email = new_email("m4")
        verified_account(email)
        with client() as c:
            h = sign_in(c, email)
            pid, sym = portfolio_with_order(c, h)
            p = c.get(f"/v1/portfolios/{pid}", headers=h).json()["data"]
            ledger = c.get(f"/v1/portfolios/{pid}/export?format=ledger", headers=h)
            assert ledger.status_code == 200
            listed = [x["portfolio_id"] for x in c.get("/v1/portfolios", headers=h).json()["data"]]
        held = {x["symbol"]: x for x in p["holdings"]}
        assert sym in held and held[sym]["quantity"] == 2
        rows = E.sql("SELECT SUM(cash_delta) FROM ledger_entry WHERE portfolio_id = ?", (pid,))[0][0]
        start, cash = float(p["starting_cash"]), float(p["cash"])
        assert abs(float(rows) - cash) < 0.01 or abs((start + float(rows)) - cash) < 0.01, (rows, start, cash)
        assert cash < start and pid in listed
        assert bc.get(f"/v1/portfolios/{pid}", headers=bh).status_code == 404
        return f"bought 2 {sym}; ledger matches cash; other user 404"

    check("M4-API-05", m4api05)

    def x08():
        email = new_email("tabs")
        verified_account(email)
        with client() as first:
            sign_in(first, email)
            cookie = first.cookies.get("regintel_refresh")
        tabs2 = []
        for _ in range(2):
            t = client()
            t.cookies.set("regintel_refresh", cookie, domain="127.0.0.1", path="/v1/auth")
            tabs2.append(t)
        with concurrent.futures.ThreadPoolExecutor(2) as pool:
            codes = [f.result().status_code for f in [pool.submit(refresh, t) for t in tabs2]]
        assert codes == [200, 200], codes
        for t in tabs2:
            assert refresh(t).status_code == 200, "a tab was signed out afterwards"
        return "both refreshes 200; both tabs stay signed in"

    check("AUTH-X08", x08)

    def j14_x10():
        email = new_email("leaver")
        verified_account(email)
        with client() as c:
            h = sign_in(c, email)
            portfolio_with_order(c, h)
            c.post("/v1/terms/chat", json={"message": "What is P/E?"}, headers=h)
            uid = c.get("/v1/auth/me", headers=h).json()["data"]["user"]["id"]
            tables = ["portfolio", "order", "ledger_entry", "holding", "order_decision_snapshot", "session_debrief", "chat_session", "chat_message"]
            before = {t: E.sql(f'SELECT COUNT(*) FROM "{t}" WHERE owner_user_id = ?', (uid,))[0][0] for t in tables}
            others_before = E.sql("SELECT COUNT(*) FROM portfolio WHERE owner_user_id != ?", (uid,))[0][0]
            bad = c.request("DELETE", "/v1/auth/me", json={"password": "Wrong-Password-123"}, headers={**h, **CSRF})
            assert bad.status_code == 401 and E.sql("SELECT COUNT(*) FROM users WHERE id = ?", (uid,))[0][0] == 1
            ok = c.request("DELETE", "/v1/auth/me", json={"password": PASSWORD}, headers={**h, **CSRF})
            assert ok.status_code == 200, ok.status_code
            after = {t: E.sql(f'SELECT COUNT(*) FROM "{t}" WHERE owner_user_id = ?', (uid,))[0][0] for t in tables}
            assert c.post("/v1/auth/login", json={"email": email, "password": PASSWORD}).status_code == 401
        assert before["portfolio"] >= 1 and before["chat_session"] >= 1 and before["ledger_entry"] >= 1
        assert all(n == 0 for n in after.values()), after
        assert E.sql("SELECT COUNT(*) FROM portfolio WHERE owner_user_id != ?", (uid,))[0][0] == others_before
        state["deleted"] = {k: v for k, v in before.items() if v}
        return "removed " + ", ".join(f"{k} {v}" for k, v in before.items() if v)

    check("AUTH-J14", j14_x10)
    results.append(("AUTH-X10", results[-1][1], "same check as AUTH-J14: " + results[-1][2]))
    print(f"{'PASS' if results[-1][1] else 'FAIL'}  AUTH-X10   {results[-1][2]}")

    def sec17():
        with client() as c:
            for i in range(2 * LOGIN_CAP + 5):  # fixed 1-minute windows: a burst may straddle two
                r = c.post("/v1/auth/login", json={"email": "burst@example.com", "password": "Wrong-Password-123"})
                if r.status_code == 429:
                    return f"429 after {i + 1} attempts in this minute"
        raise AssertionError("never limited")

    check("SEC-17", sec17)

    for c in (jc, cc, ac, bc, *tabs):
        c.close()


def log_checks() -> None:
    E.stop()
    log = E.log.read_text(encoding="utf-8", errors="replace")
    codes = [s for s in secrets_seen if re.fullmatch(r"\d{6}", s)]
    others = [s for s in secrets_seen if s not in codes] + [PASSWORD]
    leaked_codes = [c for c in set(codes) if c in log]
    record("SEC-10", not leaked_codes, f"{len(set(codes))} codes checked; {len(leaked_codes)} found in the log")
    leaked = [s for s in set(others) if s in log]
    record("SEC-11", not leaked, f"{len(set(others))} passwords and tokens checked; {len(leaked)} found in the log")


def write_report() -> Path:
    order = (
        [f"AUTH-J{i:02d}" for i in range(1, 17)]
        + [f"ROL-{i:02d}" for i in range(1, 11)]
        + [f"SEC-{i:02d}" for i in range(1, 18)]
        + ["M4-API-05"]
        + [f"AUTH-X{i:02d}" for i in range(1, 11)]
    )
    by_id = {rid: (ok, note) for rid, ok, note in results}
    lines = [
        f"# AUTH-5 manual run, {datetime.now(UTC).strftime('%Y-%m-%d %H:%M UTC')}",
        "",
        "Isolated test API (temporary database copy, file email, blank LLM keys). Rows from",
        "docs/REGINTEL_MANUAL_TEST_PLAN.md. Produced by backend/tests/manual/auth_manual_run.py.",
        "",
        "| ID | Result | Evidence |",
        "|---|---|---|",
    ]
    for rid in order:
        ok, note = by_id.get(rid, (False, "not run"))
        lines.append(f"| {rid} | {'PASS' if ok else 'FAIL'} | {note.replace('|', '/')} |")
    passed = sum(1 for rid in order if by_id.get(rid, (False,))[0])
    lines += ["", f"**{passed} of {len(order)} rows passed.**"]
    out = REPO / "docs" / "manual-runs" / f"auth5-{datetime.now(UTC).strftime('%Y%m%d')}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out


def main() -> None:
    try:
        E.start()
        print(f"Test API on {BASE} (temporary database)")
        run_rows()
        log_checks()
        out = write_report()
        print(f"\nResults written to {out}")
    finally:
        E.stop()
        time.sleep(1)
        shutil.rmtree(E.tmp, ignore_errors=True)
    failed = [r for r in results if not r[1]]
    print(f"{len(results) - len(failed)} passed, {len(failed)} failed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
