"""NSE trading calendar in Indian Standard Time.

- Weekends are never trading days.
- Holidays come only from ``data/calendar/nse_holidays.yaml``; dates are never guessed.
  When the file has no dates for a year, every weekday of that year counts as a trading
  day and ``holidays_loaded(year)`` reports False so the UI can say so.
- A trading day's end-of-day data counts as complete after 16:30 IST.
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml

IST = ZoneInfo("Asia/Kolkata")
MARKET_OPEN = time(9, 15)
MARKET_CLOSE = time(15, 30)
EOD_COMPLETE_AFTER = time(16, 30)

HOLIDAY_FILE = Path(__file__).resolve().parents[4] / "data" / "calendar" / "nse_holidays.yaml"


@lru_cache(maxsize=4)
def _load_holidays(path: str) -> dict[int, frozenset[date]]:
    p = Path(path)
    if not p.exists():
        return {}
    raw = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    out: dict[int, frozenset[date]] = {}
    for year, values in raw.items():
        days = {date.fromisoformat(str(v)) for v in (values or [])}
        out[int(year)] = frozenset(days)
    return out


class TradingCalendar:
    """Trading-day arithmetic for NSE equities."""

    def __init__(self, holidays: dict[int, frozenset[date]] | None = None) -> None:
        self._holidays = holidays if holidays is not None else _load_holidays(str(HOLIDAY_FILE))

    def holidays_loaded(self, year: int) -> bool:
        return bool(self._holidays.get(year))

    def is_holiday(self, d: date) -> bool:
        return d in self._holidays.get(d.year, frozenset())

    def is_trading_day(self, d: date) -> bool:
        return d.weekday() < 5 and not self.is_holiday(d)

    def previous_trading_day(self, d: date) -> date:
        cur = d - timedelta(days=1)
        while not self.is_trading_day(cur):
            cur -= timedelta(days=1)
        return cur

    def last_completed_trading_day(self, now: datetime) -> date:
        """Latest trading day whose EOD is complete (after 16:30 IST) at ``now``."""
        now_ist = now.astimezone(IST)
        today = now_ist.date()
        if self.is_trading_day(today) and now_ist.time() >= EOD_COMPLETE_AFTER:
            return today
        return self.previous_trading_day(today)

    def is_market_open(self, now: datetime) -> bool:
        now_ist = now.astimezone(IST)
        return self.is_trading_day(now_ist.date()) and MARKET_OPEN <= now_ist.time() <= MARKET_CLOSE

    def trading_days_between(self, start_exclusive: date, end_inclusive: date) -> list[date]:
        """Trading days strictly after ``start_exclusive`` up to and including ``end_inclusive``."""
        days: list[date] = []
        cur = start_exclusive + timedelta(days=1)
        while cur <= end_inclusive:
            if self.is_trading_day(cur):
                days.append(cur)
            cur += timedelta(days=1)
        return days

    def trading_days_behind(self, latest: date | None, now: datetime) -> int:
        """How many completed trading days are missing after ``latest``."""
        target = self.last_completed_trading_day(now)
        if latest is None:
            return -1
        return len(self.trading_days_between(latest, target))
