"""Yahoo Finance daily-bar provider via the unofficial ``yfinance`` package (fallback only).

Enabled only when MARKET_DATA_FALLBACK=yfinance. Used only for gaps the primary provider
did not fill, or when the primary is disabled or failing. Always labelled
"Yahoo Finance (unofficial)". Prices are split/dividend adjusted (adjusted=True).
"""

from __future__ import annotations

import logging
import math
import time
from collections.abc import Callable
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

from app.core.config import Settings, get_settings
from app.services.market.providers.base import DailyBar, ProviderError, ProviderUnavailable

logger = logging.getLogger("regintel.market.yahoo")

YAHOO_LABEL = "Yahoo Finance (unofficial)"
MIN_SECONDS_BETWEEN_CALLS = 1.0

# NSE symbols whose Yahoo ticker differs from "<SYMBOL>.NS"
TICKER_OVERRIDES: dict[str, str] = {
    "NIFTY 50": "^NSEI",
    "NIFTY SMLCAP 250": "NIFTYSMLCAP250.NS",
    "SENSEX": "^BSESN",
    "KVB": "KARURVYSYA.NS",
    "TATAMOTORS": "TMCV.NS",
    "CENTURYTEX": "ABREL.NS",
}


def yahoo_ticker(symbol: str) -> str:
    return TICKER_OVERRIDES.get(symbol, f"{symbol}.NS")


def _default_download(ticker: str, start: date, end_exclusive: date) -> Any:
    import yfinance as yf  # imported lazily: network only

    return yf.download(
        ticker,
        start=start.isoformat(),
        end=end_exclusive.isoformat(),
        interval="1d",
        auto_adjust=True,
        progress=False,
        multi_level_index=False,
    )


class YahooFinanceProvider:
    name = "yfinance"
    label = YAHOO_LABEL
    adjusted = True

    def __init__(
        self,
        settings: Settings | None = None,
        download: Callable[[str, date, date], Any] | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.settings = settings or get_settings()
        self._download = download or _default_download
        self._sleep = sleep
        self._last_call = 0.0
        self._cache: dict[tuple[str, date, date], list[DailyBar]] = {}

    def is_configured(self) -> tuple[bool, str]:
        if (self.settings.MARKET_DATA_FALLBACK or "").lower() != "yfinance":
            return False, "Disabled (MARKET_DATA_FALLBACK is not 'yfinance')"
        return True, ""

    def fetch_daily(self, symbol: str, start: date, end: date) -> list[DailyBar]:
        ok, reason = self.is_configured()
        if not ok:
            raise ProviderUnavailable("not_configured", reason)
        key = (symbol, start, end)
        if key in self._cache:
            return self._cache[key]
        wait = MIN_SECONDS_BETWEEN_CALLS - (time.monotonic() - self._last_call)
        if wait > 0:
            self._sleep(wait)
        self._last_call = time.monotonic()
        try:
            df = self._download(yahoo_ticker(symbol), start, end + timedelta(days=1))
        except Exception as exc:  # network / provider error
            raise ProviderError("download_failed", type(exc).__name__) from None
        bars: list[DailyBar] = []
        if df is not None and not getattr(df, "empty", True):
            for ts, r in df.iterrows():
                close = float(r["Close"])
                if math.isnan(close) or close <= 0:
                    continue
                d = ts.date()
                if not (start <= d <= end):
                    continue
                bars.append(
                    DailyBar(
                        trade_date=d,
                        open=_dec(r.get("Open", close)),
                        high=_dec(r.get("High", close)),
                        low=_dec(r.get("Low", close)),
                        close=_dec(close),
                        volume=int(_num(r.get("Volume", 0))),
                    )
                )
        self._cache[key] = bars
        return bars


def _num(v: Any) -> float:
    try:
        f = float(v)
    except (TypeError, ValueError):
        return 0.0
    return 0.0 if math.isnan(f) else f


def _dec(v: Any) -> Decimal:
    return Decimal(str(round(_num(v), 4)))
