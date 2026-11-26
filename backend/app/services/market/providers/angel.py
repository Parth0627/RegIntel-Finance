"""Angel One SmartAPI daily-bar provider (primary source).

Session rules:
- Log in once per IST day; the JWT lives in process memory only (never written to disk or logs).
- Log in again after midnight IST or when the API reports an invalid/expired token (401/AG800x).
- The one-time login code is generated from ANGEL_TOTP_SECRET at login time and never logged.

Angel One returns unadjusted prices (adjusted=False). Symbol tokens come from Angel's public
instrument master, cached as a small JSON file under STORAGE_PATH (git-ignored).
"""

from __future__ import annotations

import json
import logging
import time
from collections.abc import Callable
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path

import httpx

from app.core.config import Settings, get_settings
from app.services.market.calendar import IST
from app.services.market.providers.base import DailyBar, ProviderError, ProviderUnavailable
from app.services.market.providers.totp import totp

logger = logging.getLogger("regintel.market.angel")

BASE_URL = "https://apiconnect.angelone.in"
LOGIN_PATH = "/rest/auth/angelbroking/user/v1/loginByPassword"
CANDLE_PATH = "/rest/secure/angelbroking/historical/v1/getCandleData"
SCRIP_MASTER_URL = "https://margincalculator.angelbroking.com/OpenAPI_File/files/OpenAPIScripMaster.json"
TOKEN_CACHE_NAME = "angel_nse_tokens.json"

# Symbols whose Angel One instrument master entry is not "<SYMBOL>-EQ"
INDEX_SYMBOLS: dict[str, str] = {"NIFTY 50": "Nifty 50"}
TOKEN_ERRORS = {"AG8001", "AG8002", "AG8003"}  # invalid / expired / missing token
MIN_SECONDS_BETWEEN_CALLS = 1.0  # observed live: faster pacing triggers 403 "exceeding access rate"
MAX_RETRIES = 4
RATE_LIMIT_BACKOFF_SECONDS = 2.0  # doubles on each retry: 2, 4, 8 s
SETTLE_AFTER_LOGIN_SECONDS = 1.0  # data calls made immediately after login can be rate-limited


class AngelOneProvider:
    name = "angel"
    label = "Angel One (Direct)"
    adjusted = False

    def __init__(
        self,
        settings: Settings | None = None,
        client: httpx.Client | None = None,
        clock: Callable[[], datetime] | None = None,
        sleep: Callable[[float], None] = time.sleep,
        token_cache_dir: Path | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self._client = client
        self._clock = clock or (lambda: datetime.now(timezone.utc))
        self._sleep = sleep
        self._cache_dir = token_cache_dir or Path(self.settings.STORAGE_PATH)
        self._jwt: str | None = None
        self._session_day: date | None = None
        self._tokens: dict[str, str] | None = None
        self._last_call = 0.0
        self.login_count = 0

    # ----------------------------------------------------------------- configuration
    def is_configured(self) -> tuple[bool, str]:
        s = self.settings
        if (s.BROKER_PROVIDER or "").lower() != "angel":
            return False, "Disabled (BROKER_PROVIDER is not 'angel')"
        missing = [
            name
            for name in ("ANGEL_API_KEY", "ANGEL_CLIENT_CODE", "ANGEL_PIN", "ANGEL_TOTP_SECRET")
            if not getattr(s, name, "")
        ]
        if missing:
            return False, f"Not configured (missing {', '.join(missing)})"
        return True, ""

    @property
    def client(self) -> httpx.Client:
        if self._client is None:
            self._client = httpx.Client(timeout=30.0)
        return self._client

    def _headers(self, with_auth: bool) -> dict[str, str]:
        h = {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "X-UserType": "USER",
            "X-SourceID": "WEB",
            "X-ClientLocalIP": "127.0.0.1",
            "X-ClientPublicIP": "127.0.0.1",
            "X-MACAddress": "00:00:00:00:00:00",
            "X-PrivateKey": self.settings.ANGEL_API_KEY,
        }
        if with_auth and self._jwt:
            h["Authorization"] = f"Bearer {self._jwt}"
        return h

    # ----------------------------------------------------------------- session
    def _today_ist(self) -> date:
        return self._clock().astimezone(IST).date()

    def _session_valid(self) -> bool:
        return self._jwt is not None and self._session_day == self._today_ist()

    def login(self) -> None:
        ok, reason = self.is_configured()
        if not ok:
            raise ProviderUnavailable("not_configured", reason)
        body = {
            "clientcode": self.settings.ANGEL_CLIENT_CODE,
            "password": self.settings.ANGEL_PIN,
            "totp": totp(self.settings.ANGEL_TOTP_SECRET),
        }
        try:
            resp = self.client.post(BASE_URL + LOGIN_PATH, headers=self._headers(False), json=body)
        except httpx.HTTPError as exc:
            raise ProviderError("network_error", type(exc).__name__) from None
        payload = _json(resp)
        if resp.status_code != 200 or not payload.get("status") or not (payload.get("data") or {}).get("jwtToken"):
            raise ProviderError(
                "login_failed",
                f"http {resp.status_code}, errorcode {payload.get('errorcode') or '-'}, "
                f"message {str(payload.get('message') or '-')[:120]}",
            )
        self._jwt = payload["data"]["jwtToken"]
        self._session_day = self._today_ist()
        self.login_count += 1
        logger.info("Angel One login succeeded (session day %s)", self._session_day)
        self._sleep(SETTLE_AFTER_LOGIN_SECONDS)

    def _ensure_session(self) -> None:
        if not self._session_valid():
            self._jwt = None
            self.login()

    # ----------------------------------------------------------------- symbol tokens
    def _load_tokens(self) -> dict[str, str]:
        if self._tokens is not None:
            return self._tokens
        cache = self._cache_dir / TOKEN_CACHE_NAME
        if cache.exists():
            self._tokens = json.loads(cache.read_text(encoding="utf-8"))
            return self._tokens
        try:
            resp = self.client.get(SCRIP_MASTER_URL, timeout=120.0)
        except httpx.HTTPError as exc:
            raise ProviderError("network_error", f"instrument master: {type(exc).__name__}") from None
        if resp.status_code != 200:
            raise ProviderError("instrument_master_failed", f"http {resp.status_code}")
        tokens: dict[str, str] = {}
        index_names = {v: k for k, v in INDEX_SYMBOLS.items()}
        for row in resp.json():
            if row.get("exch_seg") != "NSE":
                continue
            sym = str(row.get("symbol") or "")
            if sym.endswith("-EQ"):
                tokens[sym[:-3]] = str(row["token"])
            elif sym in index_names:
                tokens[index_names[sym]] = str(row["token"])
        self._cache_dir.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps(tokens), encoding="utf-8")
        self._tokens = tokens
        return tokens

    def symbol_token(self, symbol: str) -> str:
        token = self._load_tokens().get(symbol.upper())
        if not token:
            raise ProviderError("symbol_not_found", symbol)
        return token

    # ----------------------------------------------------------------- data
    def _throttle(self) -> None:
        wait = MIN_SECONDS_BETWEEN_CALLS - (time.monotonic() - self._last_call)
        if wait > 0:
            self._sleep(wait)
        self._last_call = time.monotonic()

    def fetch_daily(self, symbol: str, start: date, end: date) -> list[DailyBar]:
        token = self.symbol_token(symbol)
        self._ensure_session()
        body = {
            "exchange": "NSE",
            "symboltoken": token,
            "interval": "ONE_DAY",
            # Daily candles are timestamped 00:00 IST, so the window must start at 00:00 to include `start`
            "fromdate": f"{start.isoformat()} 00:00",
            "todate": f"{end.isoformat()} 15:30",
        }
        relogged = False
        for attempt in range(MAX_RETRIES):
            self._throttle()
            try:
                resp = self.client.post(BASE_URL + CANDLE_PATH, headers=self._headers(True), json=body)
            except httpx.HTTPError as exc:
                if attempt == MAX_RETRIES - 1:
                    raise ProviderError("network_error", type(exc).__name__) from None
                self._sleep(2**attempt)
                continue
            payload = _json(resp)
            code = str(payload.get("errorcode") or "")
            if resp.status_code == 401 or code in TOKEN_ERRORS:
                if relogged:
                    raise ProviderError("auth_failed", f"http {resp.status_code}, errorcode {code or '-'}")
                logger.info("Angel One token rejected (%s); logging in again", code or resp.status_code)
                self._jwt = None
                self.login()
                relogged = True
                continue
            # Angel One reports rate limiting as 429, or as 403 "Access denied because of exceeding access rate"
            rate_limited_403 = resp.status_code == 403 and "access rate" in resp.text.lower()
            if resp.status_code == 429 or rate_limited_403 or resp.status_code >= 500:
                if rate_limited_403:
                    resp = httpx.Response(429)  # report it as a rate limit below
                if attempt == MAX_RETRIES - 1:
                    raise ProviderError("rate_limited" if resp.status_code == 429 else "server_error",
                                        f"http {resp.status_code}")
                self._sleep(RATE_LIMIT_BACKOFF_SECONDS * (2**attempt))
                continue
            if resp.status_code != 200 or not payload.get("status"):
                raise ProviderError("request_failed", f"http {resp.status_code}, errorcode {code or '-'}")
            return _parse_candles(payload.get("data") or [], start, end)
        raise ProviderError("request_failed", "retries exhausted")


def _json(resp: httpx.Response) -> dict:
    try:
        data = resp.json()
        return data if isinstance(data, dict) else {}
    except ValueError:
        return {}


def _parse_candles(rows: list, start: date, end: date) -> list[DailyBar]:
    bars: list[DailyBar] = []
    for row in rows:
        try:
            ts, o, h, low, c, v = row[:6]
            d = datetime.fromisoformat(str(ts)).date()
        except (ValueError, TypeError):
            continue
        if not (start <= d <= end) or c is None or float(c) <= 0:
            continue
        bars.append(
            DailyBar(
                trade_date=d,
                open=Decimal(str(o)),
                high=Decimal(str(h)),
                low=Decimal(str(low)),
                close=Decimal(str(c)),
                volume=int(v or 0),
            )
        )
    return bars
