"""Fix 2: market data freshness, refresh routing, provider sessions and truthful status.

All tests are offline: providers are fakes or use recorded responses (httpx.MockTransport,
in-memory DataFrames). No network, no broker, no Yahoo.
"""

from __future__ import annotations

import json
import logging
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from types import SimpleNamespace

import httpx
import pandas as pd
import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.models.instruments import Instrument
from app.models.market import PriceBar, ProviderRun
from app.services.market.calendar import IST, TradingCalendar
from app.services.market.market_status import build_market_status
from app.services.market.price_refresh import PriceRefreshService, latest_real_bar_date
from app.services.market.providers.angel import AngelOneProvider
from app.services.market.providers.base import DailyBar, ProviderError
from app.services.market.providers.totp import totp
from app.services.market.providers.yahoo import YahooFinanceProvider
from app.services.market.refresh_scheduler import refresh_due

HOLIDAY = date(2026, 11, 24)  # test-only holiday, not a claim about the real NSE calendar
CAL = TradingCalendar({2026: frozenset({HOLIDAY})})


def ist(y, m, d, hh, mm=0) -> datetime:
    return datetime(y, m, d, hh, mm, tzinfo=IST)


# ----------------------------------------------------------------------------- calendar
class TestCalendar:
    def test_weekend_is_not_trading_day(self):
        assert not CAL.is_trading_day(date(2026, 11, 21))  # Saturday
        assert not CAL.is_trading_day(date(2026, 11, 22))  # Sunday
        assert CAL.is_trading_day(date(2026, 11, 23))

    def test_holiday_from_file_is_skipped(self):
        assert not CAL.is_trading_day(HOLIDAY)
        assert CAL.previous_trading_day(date(2026, 11, 25)) == date(2026, 11, 23)

    def test_eod_complete_boundary_at_1630_ist(self):
        assert CAL.last_completed_trading_day(ist(2026, 11, 25, 16, 29)) == date(2026, 11, 23)
        assert CAL.last_completed_trading_day(ist(2026, 11, 25, 16, 30)) == date(2026, 11, 25)

    def test_weekend_maps_to_friday(self):
        assert CAL.last_completed_trading_day(ist(2026, 11, 22, 12)) == date(2026, 11, 20)

    def test_utc_clock_is_converted_to_ist(self):
        # 11:05 UTC = 16:35 IST on a trading day
        assert CAL.last_completed_trading_day(datetime(2026, 11, 25, 11, 5, tzinfo=timezone.utc)) == date(2026, 11, 25)

    def test_market_open_window(self):
        assert CAL.is_market_open(ist(2026, 11, 25, 9, 15))
        assert CAL.is_market_open(ist(2026, 11, 25, 15, 30))
        assert not CAL.is_market_open(ist(2026, 11, 25, 15, 31))
        assert not CAL.is_market_open(ist(2026, 11, 24, 11))  # holiday
        assert not CAL.is_market_open(ist(2026, 11, 21, 11))  # Saturday

    def test_missing_trading_days(self):
        days = CAL.trading_days_between(date(2026, 11, 20), date(2026, 11, 26))
        assert days == [date(2026, 11, 23), date(2026, 11, 25), date(2026, 11, 26)]

    def test_empty_holiday_year_reports_not_loaded(self):
        cal = TradingCalendar({2026: frozenset()})
        assert not cal.holidays_loaded(2026)
        assert CAL.holidays_loaded(2026)


# ----------------------------------------------------------------------------- fixtures
@pytest.fixture
def session_factory():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    with factory() as s:
        s.add_all(
            [
                Instrument(instrument_id="i-tcs", symbol="TCS", name="TCS", isin="INE467B01029", exchange="NSE"),
                Instrument(instrument_id="i-infy", symbol="INFY", name="Infosys", isin="INE009A01021", exchange="NSE"),
            ]
        )
        for inst in ("i-tcs", "i-infy"):
            s.add(_bar(inst, date(2026, 11, 20), "yfinance", True, "100"))
        # Synthetic bar on a missing day: must be replaced, and must not count as "real"
        s.add(_bar("i-tcs", date(2026, 11, 23), "demo-seed", True, "999"))
        s.commit()
    return factory


def _bar(inst: str, d: date, source: str, adjusted: bool, close: str) -> PriceBar:
    c = Decimal(close)
    return PriceBar(instrument_id=inst, trade_date=d, open=c, high=c, low=c, close=c, volume=10,
                    adjusted=adjusted, source=source)


class FakeProvider:
    def __init__(self, name, adjusted, configured=True, data=None, fail=None):
        self.name, self.label, self.adjusted = name, name, adjusted
        self._configured = configured
        self.data = data or {}
        self.fail = fail or {}
        self.calls: list[tuple[str, date, date]] = []

    def is_configured(self):
        return (True, "") if self._configured else (False, "Disabled for test")

    def fetch_daily(self, symbol, start, end):
        self.calls.append((symbol, start, end))
        if symbol in self.fail:
            raise ProviderError(self.fail[symbol])
        return [b for b in self.data.get(symbol, []) if start <= b.trade_date <= end]


def bars(*days, close="200"):
    c = Decimal(close)
    return [DailyBar(d, c, c, c, c, 1000) for d in days]


NOW = ist(2026, 11, 25, 18, 0)  # target day = 2026-11-25 (24th is the test holiday)
MISSING = [date(2026, 11, 23), date(2026, 11, 25)]


def make_service(factory, primary, fallback):
    return PriceRefreshService(factory, primary, fallback, calendar=CAL, clock=lambda: NOW)


def real_bars(factory, inst):
    with factory() as s:
        return {
            b.trade_date: b
            for b in s.execute(
                select(PriceBar).where(PriceBar.instrument_id == inst, PriceBar.source != "demo-seed")
            ).scalars()
        }


# ----------------------------------------------------------------------------- refresh
class TestRefresh:
    def test_fills_missing_days_from_primary_and_is_idempotent(self, session_factory):
        primary = FakeProvider("angel", False, data={"TCS": bars(*MISSING), "INFY": bars(*MISSING)})
        fallback = FakeProvider("yfinance", True)
        svc = make_service(session_factory, primary, fallback)

        first = svc.run()
        assert first.rows_added == {"angel": 4}
        assert first.demo_bars_replaced == 1
        assert fallback.calls == []
        tcs = real_bars(session_factory, "i-tcs")
        assert tcs[date(2026, 11, 23)].source == "angel" and tcs[date(2026, 11, 23)].adjusted is False

        second = svc.run()
        assert second.status == "up_to_date"
        assert second.rows_added == {}
        with session_factory() as s:
            assert s.scalar(select(func.count()).select_from(PriceBar)) == 6  # 2 old + 4 new, demo gone

    def test_fallback_only_for_gaps(self, session_factory):
        primary = FakeProvider("angel", False, data={"TCS": bars(date(2026, 11, 23)), "INFY": bars(*MISSING)})
        fallback = FakeProvider("yfinance", True, data={"TCS": bars(*MISSING, close="300")})
        report = make_service(session_factory, primary, fallback).run()
        assert report.rows_added == {"angel": 3, "yfinance": 1}
        assert fallback.calls == [("TCS", date(2026, 11, 25), date(2026, 11, 25))]
        tcs = real_bars(session_factory, "i-tcs")
        assert tcs[date(2026, 11, 23)].source == "angel"
        assert tcs[date(2026, 11, 25)].source == "yfinance"

    def test_primary_disabled_uses_fallback(self, session_factory):
        primary = FakeProvider("angel", False, configured=False)
        fallback = FakeProvider("yfinance", True, data={"TCS": bars(*MISSING), "INFY": bars(*MISSING)})
        report = make_service(session_factory, primary, fallback).run()
        assert primary.calls == []
        assert report.rows_added == {"yfinance": 4}

    def test_primary_login_failure_stops_primary_and_falls_back(self, session_factory):
        primary = FakeProvider("angel", False, fail={"INFY": "login_failed", "TCS": "login_failed"})
        fallback = FakeProvider("yfinance", True, data={"TCS": bars(*MISSING), "INFY": bars(*MISSING)})
        report = make_service(session_factory, primary, fallback).run()
        assert len(primary.calls) == 1  # no retry storm after a login failure
        assert report.rows_added["yfinance"] == 4
        with session_factory() as s:
            runs = {r.provider: r for r in s.execute(select(ProviderRun)).scalars()}
        assert runs["angel"].ok is False and "login_failed" in runs["angel"].error
        assert runs["yfinance"].ok is True and runs["yfinance"].rows == 4

    def test_real_bar_is_never_overwritten(self, session_factory):
        with session_factory() as s:
            s.add(_bar("i-infy", date(2026, 11, 23), "angel", False, "123"))
            s.commit()
        primary = FakeProvider("angel", False, data={})
        fallback = FakeProvider("yfinance", True, data={"INFY": bars(*MISSING, close="555")})
        svc = make_service(session_factory, primary, fallback)
        # Force the fallback to return a bar for a day that already has a real bar
        svc._insert_bar(session_factory(), "i-infy", bars(date(2026, 11, 23), close="555")[0], fallback)
        infy = real_bars(session_factory, "i-infy")
        assert infy[date(2026, 11, 23)].close == Decimal("123")
        assert infy[date(2026, 11, 23)].source == "angel"

    def test_unfilled_days_are_reported(self, session_factory):
        primary = FakeProvider("angel", False, data={"TCS": bars(date(2026, 11, 23))})
        fallback = FakeProvider("yfinance", True, configured=False)
        report = make_service(session_factory, primary, fallback).run(symbols=["TCS"])
        assert report.unfilled == {"TCS": ["2026-11-25"]}

    def test_backfill_from_fills_older_days_without_a_real_bar(self, session_factory):
        older = [date(2026, 11, 18), date(2026, 11, 19)]
        primary = FakeProvider("angel", False, data={"TCS": bars(*older, *MISSING)})
        fallback = FakeProvider("yfinance", True, configured=False)
        report = make_service(session_factory, primary, fallback).run(
            symbols=["TCS"], backfill_from=date(2026, 11, 18)
        )
        # 18th and 19th are new; 20th already had a real bar; 23rd and 25th were missing
        assert report.rows_added == {"angel": 4}
        assert primary.calls == [("TCS", date(2026, 11, 18), date(2026, 11, 25))]
        tcs = real_bars(session_factory, "i-tcs")
        assert set(tcs) == {date(2026, 11, 18), date(2026, 11, 19), date(2026, 11, 20), *MISSING}
        assert tcs[date(2026, 11, 20)].source == "yfinance"  # existing real bar untouched

    def test_without_backfill_from_only_newer_days_are_fetched(self, session_factory):
        primary = FakeProvider("angel", False, data={"TCS": bars(*MISSING)})
        make_service(session_factory, primary, FakeProvider("yfinance", True, configured=False)).run(symbols=["TCS"])
        assert primary.calls == [("TCS", date(2026, 11, 23), date(2026, 11, 25))]

    def test_latest_real_date_ignores_demo_seed(self, session_factory):
        with session_factory() as s:
            s.add(_bar("i-infy", date(2026, 12, 1), "demo-seed", True, "1"))
            s.commit()
            assert latest_real_bar_date(s) == date(2026, 11, 20)


# ----------------------------------------------------------------------------- status chips
class TestStatus:
    def test_chips_and_staleness(self, session_factory):
        primary = FakeProvider("angel", False)
        fallback = FakeProvider("yfinance", True, configured=False)
        with session_factory() as s:
            st = build_market_status(s, primary, fallback, calendar=CAL, clock=lambda: NOW)
        assert st["prices_as_of"] == "2026-11-20"
        assert st["last_completed_trading_day"] == "2026-11-25"
        assert st["trading_days_behind"] == 2 and st["is_stale"] is True
        chips = {c["name"]: c for c in st["providers"]}
        assert chips["angel"]["state"] == "amber" and chips["angel"]["reason"] == "Never run"
        assert chips["yfinance"]["state"] == "grey" and "Disabled" in chips["yfinance"]["reason"]

    def test_green_after_successful_run(self, session_factory):
        primary = FakeProvider("angel", False, data={"TCS": bars(*MISSING), "INFY": bars(*MISSING)})
        make_service(session_factory, primary, FakeProvider("yfinance", True)).run()
        with session_factory() as s:
            st = build_market_status(s, primary, FakeProvider("yfinance", True), calendar=CAL, clock=lambda: NOW)
        chips = {c["name"]: c for c in st["providers"]}
        assert st["prices_as_of"] == "2026-11-25" and st["is_stale"] is False
        assert chips["angel"]["state"] == "green"
        assert chips["yfinance"]["state"] == "amber"  # configured, never needed

    def test_failed_last_run_is_amber(self, session_factory):
        with session_factory() as s:
            s.add(ProviderRun(provider="angel", started=NOW, finished=NOW, ok=False, rows=0, error="login_failed"))
            s.commit()
            st = build_market_status(s, FakeProvider("angel", False), FakeProvider("yfinance", True),
                                     calendar=CAL, clock=lambda: NOW)
        chip = st["providers"][0]
        assert chip["state"] == "amber" and "login_failed" in chip["reason"]


# ----------------------------------------------------------------------------- scheduler
class TestScheduler:
    def test_waits_for_1645_on_target_day(self):
        latest = date(2026, 11, 23)
        assert not refresh_due(latest, ist(2026, 11, 25, 16, 40), CAL, None)
        assert refresh_due(latest, ist(2026, 11, 25, 16, 50), CAL, None)

    def test_catch_up_any_time_when_behind_previous_day(self):
        assert refresh_due(date(2026, 11, 20), ist(2026, 11, 25, 10, 0), CAL, None)

    def test_not_due_when_up_to_date_or_recently_attempted(self):
        assert not refresh_due(date(2026, 11, 25), ist(2026, 11, 25, 18, 0), CAL, None)
        recent = ist(2026, 11, 25, 17, 30)
        assert not refresh_due(date(2026, 11, 23), ist(2026, 11, 25, 18, 0), CAL, recent)


# ----------------------------------------------------------------------------- providers
class TestTotp:
    def test_rfc6238_sha1_vectors(self):
        secret = "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"  # base32 of the RFC test key "12345678901234567890"
        assert totp(secret, for_time=59) == "287082"
        assert totp(secret, for_time=1111111109) == "081804"


FAKE_SECRETS = SimpleNamespace(
    BROKER_PROVIDER="angel",
    ANGEL_API_KEY="test-api-key-XYZ",
    ANGEL_CLIENT_CODE="TESTCLIENT",
    ANGEL_PIN="9999",
    ANGEL_TOTP_SECRET="GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ",
    MARKET_DATA_FALLBACK="yfinance",
    STORAGE_PATH="unused",
)


class FakeAngelServer:
    """Recorded-shape Angel One responses; tracks logins and rejects stale tokens."""

    def __init__(self):
        self.logins = 0
        self.valid_token = None
        self.expire_next_candle = False
        self.rate_limit_next = 0

    def handler(self, request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("loginByPassword"):
            self.logins += 1
            self.valid_token = f"jwt-{self.logins}"
            return httpx.Response(200, json={"status": True, "message": "SUCCESS", "errorcode": "",
                                             "data": {"jwtToken": self.valid_token, "refreshToken": "r", "feedToken": "f"}})
        if request.url.path.endswith("getCandleData"):
            self.last_candle_body = json.loads(request.content)
            auth = request.headers.get("Authorization", "")
            if self.rate_limit_next > 0:
                self.rate_limit_next -= 1
                # Recorded Angel One response body for rate limiting (plain text, HTTP 403)
                return httpx.Response(403, text="Access denied because of exceeding access rate")
            if self.expire_next_candle or auth != f"Bearer {self.valid_token}":
                self.expire_next_candle = False
                return httpx.Response(401, json={"status": False, "message": "Invalid Token", "errorcode": "AG8001"})
            return httpx.Response(200, json={"status": True, "data": [
                ["2026-11-23T00:00:00+05:30", 3400.0, 3450.5, 3390.0, 3440.25, 123456],
                ["2026-11-25T00:00:00+05:30", 3441.0, 3460.0, 3420.0, 3455.0, 98765],
            ]})
        return httpx.Response(404)


@pytest.fixture
def angel(tmp_path):
    server = FakeAngelServer()
    clock = {"now": ist(2026, 11, 25, 17, 0)}
    (tmp_path / "angel_nse_tokens.json").write_text(json.dumps({"TCS": "11536"}), encoding="utf-8")
    provider = AngelOneProvider(
        settings=FAKE_SECRETS,
        client=httpx.Client(transport=httpx.MockTransport(server.handler)),
        clock=lambda: clock["now"],
        sleep=lambda s: None,
        token_cache_dir=tmp_path,
    )
    return provider, server, clock


class TestAngelSession:
    def test_logs_in_once_and_parses_candles(self, angel):
        provider, server, _ = angel
        got = provider.fetch_daily("TCS", date(2026, 11, 23), date(2026, 11, 25))
        provider.fetch_daily("TCS", date(2026, 11, 23), date(2026, 11, 25))
        assert server.logins == 1
        assert [b.trade_date for b in got] == [date(2026, 11, 23), date(2026, 11, 25)]
        # Daily candles are stamped 00:00 IST; a 09:15 start would drop the first day
        assert server.last_candle_body["fromdate"] == "2026-11-23 00:00"
        assert server.last_candle_body["interval"] == "ONE_DAY"
        assert got[0].close == Decimal("3440.25") and got[0].volume == 123456

    def test_relogin_on_401(self, angel):
        provider, server, _ = angel
        provider.fetch_daily("TCS", date(2026, 11, 23), date(2026, 11, 25))
        server.expire_next_candle = True
        provider.fetch_daily("TCS", date(2026, 11, 23), date(2026, 11, 25))
        assert server.logins == 2

    def test_403_access_rate_is_retried_with_backoff(self, angel):
        provider, server, _ = angel
        sleeps: list[float] = []
        provider._sleep = sleeps.append
        server.rate_limit_next = 2
        got = provider.fetch_daily("TCS", date(2026, 11, 23), date(2026, 11, 25))
        assert len(got) == 2
        assert server.logins == 1  # rate limiting is not treated as an auth failure
        assert 2.0 in sleeps and 4.0 in sleeps

    def test_persistent_403_access_rate_reports_rate_limited(self, angel):
        provider, server, _ = angel
        server.rate_limit_next = 99
        with pytest.raises(ProviderError) as exc:
            provider.fetch_daily("TCS", date(2026, 11, 23), date(2026, 11, 25))
        assert exc.value.kind == "rate_limited"

    def test_relogin_after_midnight_ist(self, angel):
        provider, server, clock = angel
        provider.fetch_daily("TCS", date(2026, 11, 23), date(2026, 11, 25))
        clock["now"] = ist(2026, 11, 26, 0, 5)
        provider.fetch_daily("TCS", date(2026, 11, 23), date(2026, 11, 25))
        assert server.logins == 2

    def test_unknown_symbol_and_not_configured(self, angel, tmp_path):
        provider, _, _ = angel
        with pytest.raises(ProviderError) as exc:
            provider.fetch_daily("NOPE", date(2026, 11, 23), date(2026, 11, 25))
        assert exc.value.kind == "symbol_not_found"
        off = AngelOneProvider(settings=SimpleNamespace(**{**vars(FAKE_SECRETS), "BROKER_PROVIDER": "none"}),
                               token_cache_dir=tmp_path)
        assert off.is_configured()[0] is False

    def test_no_secret_in_logs_or_errors(self, angel, caplog):
        provider, server, _ = angel
        caplog.set_level(logging.DEBUG)
        provider.fetch_daily("TCS", date(2026, 11, 23), date(2026, 11, 25))
        bad = AngelOneProvider(
            settings=FAKE_SECRETS,
            client=httpx.Client(transport=httpx.MockTransport(
                lambda r: httpx.Response(401, json={"status": False, "message": "Invalid totp", "errorcode": "AB1050"}))),
            token_cache_dir=provider._cache_dir,
        )
        with pytest.raises(ProviderError) as exc:
            bad.fetch_daily("TCS", date(2026, 11, 23), date(2026, 11, 25))
        text = caplog.text + str(exc.value)
        for secret in ("test-api-key-XYZ", "TESTCLIENT", "9999", FAKE_SECRETS.ANGEL_TOTP_SECRET, "jwt-1"):
            assert secret not in text
        assert exc.value.kind == "login_failed"


class TestYahooProvider:
    def test_parses_recorded_frame_and_respects_setting(self):
        frame = pd.DataFrame(
            {"Open": [10.0, 11.0], "High": [12.0, 12.5], "Low": [9.5, 10.5], "Close": [11.5, float("nan")],
             "Volume": [1000, 2000]},
            index=pd.to_datetime(["2026-11-23", "2026-11-25"]),
        )
        calls = []
        yp = YahooFinanceProvider(settings=FAKE_SECRETS, download=lambda t, s, e: calls.append((t, s, e)) or frame,
                                  sleep=lambda s: None)
        got = yp.fetch_daily("TCS", date(2026, 11, 23), date(2026, 11, 25))
        assert calls == [("TCS.NS", date(2026, 11, 23), date(2026, 11, 26))]  # end is exclusive in yfinance
        assert [b.trade_date for b in got] == [date(2026, 11, 23)]  # NaN close dropped
        yp.fetch_daily("TCS", date(2026, 11, 23), date(2026, 11, 25))
        assert len(calls) == 1  # cached within the run
        assert yp.label == "Yahoo Finance (unofficial)"
        off = YahooFinanceProvider(settings=SimpleNamespace(MARKET_DATA_FALLBACK="none"))
        assert off.is_configured()[0] is False
