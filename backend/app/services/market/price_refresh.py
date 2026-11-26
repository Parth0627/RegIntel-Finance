"""Idempotent end-of-day price refresh.

For each active instrument:
1. Find the last *real* bar (any source except ``demo-seed``).
2. Compute missing trading days up to the last completed trading day (16:30 IST rule).
3. Fetch from the primary provider (Angel One); fall back to Yahoo Finance (unofficial)
   only for days the primary did not return, or when the primary is disabled or failing.
4. Insert one bar per missing day. A real bar is never overwritten; a synthetic
   ``demo-seed`` bar on the same day is replaced.

Every run writes one ``provider_run`` row per provider used. Running twice adds nothing.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.models.instruments import Instrument
from app.models.market import PriceBar, ProviderRun
from app.services.market.calendar import TradingCalendar
from app.services.market.providers.base import DailyBar, DailyBarProvider, ProviderError, ProviderUnavailable

logger = logging.getLogger("regintel.market.refresh")

DEMO_SOURCE = "demo-seed"
# A little over a year, so 1-year returns have a base price even after holidays.
NO_HISTORY_LOOKBACK_DAYS = 400
MAX_ERROR_TEXT = 2000

_run_lock = threading.Lock()


@dataclass
class RefreshReport:
    status: str  # "completed" | "skipped_running" | "up_to_date"
    target_date: date | None = None
    started: datetime | None = None
    finished: datetime | None = None
    symbols_checked: int = 0
    symbols_up_to_date: int = 0
    rows_added: dict[str, int] = field(default_factory=dict)
    demo_bars_replaced: int = 0
    errors: list[str] = field(default_factory=list)
    unfilled: dict[str, list[str]] = field(default_factory=dict)

    @property
    def duration_seconds(self) -> float:
        if self.started and self.finished:
            return round((self.finished - self.started).total_seconds(), 2)
        return 0.0

    def as_dict(self) -> dict:
        return {
            "status": self.status,
            "target_date": self.target_date.isoformat() if self.target_date else None,
            "started": self.started.isoformat() if self.started else None,
            "finished": self.finished.isoformat() if self.finished else None,
            "duration_seconds": self.duration_seconds,
            "symbols_checked": self.symbols_checked,
            "symbols_up_to_date": self.symbols_up_to_date,
            "rows_added": self.rows_added,
            "demo_bars_replaced": self.demo_bars_replaced,
            "errors": self.errors,
            "unfilled": self.unfilled,
        }


def missing_trading_days(
    session: Session,
    calendar: TradingCalendar,
    instrument_id: str,
    target: date,
    backfill_from: date | None = None,
) -> list[date]:
    """Trading days up to target that still need a real bar.

    Normally: days after the latest real bar (or the last NO_HISTORY_LOOKBACK_DAYS
    when there is none). With backfill_from: every day from that date on with no real bar.
    """
    last_real = latest_real_bar_date(session, instrument_id)
    if backfill_from is None:
        start_after = last_real or (target - timedelta(days=NO_HISTORY_LOOKBACK_DAYS))
        return calendar.trading_days_between(start_after, target)
    have = set(
        session.scalars(
            select(PriceBar.trade_date).where(
                PriceBar.instrument_id == instrument_id,
                PriceBar.source != DEMO_SOURCE,
                PriceBar.trade_date >= backfill_from,
            )
        )
    )
    days = calendar.trading_days_between(backfill_from - timedelta(days=1), target)
    return [d for d in days if d not in have]


def latest_real_bar_date(session: Session, instrument_id: str | None = None) -> date | None:
    stmt = select(func.max(PriceBar.trade_date)).where(PriceBar.source != DEMO_SOURCE)
    if instrument_id:
        stmt = stmt.where(PriceBar.instrument_id == instrument_id)
    return session.scalar(stmt)


class PriceRefreshService:
    def __init__(
        self,
        session_factory: Callable[[], Session],
        primary: DailyBarProvider | None,
        fallback: DailyBarProvider | None,
        calendar: TradingCalendar | None = None,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self.session_factory = session_factory
        self.primary = primary
        self.fallback = fallback
        self.calendar = calendar or TradingCalendar()
        self.clock = clock or (lambda: datetime.now(timezone.utc))

    def run(self, symbols: Sequence[str] | None = None, backfill_from: date | None = None) -> RefreshReport:
        """Fill missing trading days up to the last completed one.

        backfill_from: also fill days from this date onwards that have no real bar,
        even if they are older than the latest real bar (used to extend history).
        """
        if not _run_lock.acquire(blocking=False):
            return RefreshReport(status="skipped_running")
        try:
            return self._run(symbols, backfill_from)
        finally:
            _run_lock.release()

    # ------------------------------------------------------------------ internals
    def _usable(self, provider: DailyBarProvider | None) -> tuple[bool, str]:
        if provider is None:
            return False, "not set"
        return provider.is_configured()

    def _run(self, symbols: Sequence[str] | None, backfill_from: date | None = None) -> RefreshReport:
        now = self.clock()
        target = self.calendar.last_completed_trading_day(now)
        report = RefreshReport(status="completed", target_date=target, started=now)
        primary_ok, primary_reason = self._usable(self.primary)
        fallback_ok, _ = self._usable(self.fallback)
        primary_down_reason: str | None = None if primary_ok else primary_reason
        stats: dict[str, dict] = {}

        def stat(provider: DailyBarProvider) -> dict:
            return stats.setdefault(provider.name, {"rows": 0, "errors": [], "fatal": None, "used": False})

        session = self.session_factory()
        try:
            stmt = select(Instrument).where(Instrument.is_active.is_(True)).order_by(Instrument.symbol)
            if symbols:
                stmt = stmt.where(Instrument.symbol.in_([s.upper() for s in symbols]))
            instruments = list(session.execute(stmt).scalars().all())

            for inst in instruments:
                report.symbols_checked += 1
                missing = missing_trading_days(session, self.calendar, inst.instrument_id, target, backfill_from)
                if not missing:
                    report.symbols_up_to_date += 1
                    continue

                fetched: dict[date, tuple[DailyBar, DailyBarProvider]] = {}

                # 1. Primary provider
                if primary_down_reason is None and self.primary is not None:
                    st = stat(self.primary)
                    st["used"] = True
                    try:
                        for bar in self.primary.fetch_daily(inst.symbol, missing[0], missing[-1]):
                            if bar.trade_date in missing:
                                fetched[bar.trade_date] = (bar, self.primary)
                    except ProviderUnavailable as exc:
                        primary_down_reason = exc.detail or exc.kind
                        st["fatal"] = exc.kind
                    except ProviderError as exc:
                        st["errors"].append(f"{inst.symbol}: {exc.kind}")
                        if exc.kind in {"login_failed", "auth_failed", "instrument_master_failed"}:
                            primary_down_reason = exc.kind
                            st["fatal"] = exc.kind
                            logger.warning("Primary provider unavailable for this run: %s", exc.kind)

                # 2. Fallback only for gaps
                gaps = [d for d in missing if d not in fetched]
                if gaps and fallback_ok and self.fallback is not None:
                    st = stat(self.fallback)
                    st["used"] = True
                    try:
                        for bar in self.fallback.fetch_daily(inst.symbol, gaps[0], gaps[-1]):
                            if bar.trade_date in gaps:
                                fetched[bar.trade_date] = (bar, self.fallback)
                    except ProviderError as exc:
                        st["errors"].append(f"{inst.symbol}: {exc.kind}")

                # 3. Upsert (never overwrite a real bar)
                for d, (bar, provider) in sorted(fetched.items()):
                    added, replaced_demo = self._insert_bar(session, inst.instrument_id, bar, provider)
                    if added:
                        stat(provider)["rows"] += 1
                    report.demo_bars_replaced += replaced_demo
                session.commit()

                still_missing = [d.isoformat() for d in missing if d not in fetched]
                if still_missing:
                    report.unfilled[inst.symbol] = still_missing

            finished = self.clock()
            report.finished = finished
            for name, st in stats.items():
                if not st["used"]:
                    continue
                report.rows_added[name] = st["rows"]
                report.errors.extend(f"{name}: {e}" for e in st["errors"])
                if st["fatal"]:
                    report.errors.append(f"{name}: {st['fatal']}")
                error_text = "; ".join(([st["fatal"]] if st["fatal"] else []) + st["errors"]) or None
                session.add(
                    ProviderRun(
                        provider=name,
                        started=now,
                        finished=finished,
                        ok=st["fatal"] is None,
                        rows=st["rows"],
                        error=error_text[:MAX_ERROR_TEXT] if error_text else None,
                    )
                )
            if primary_down_reason and self.primary is not None and not stats.get(self.primary.name, {}).get("used"):
                report.errors.append(f"{self.primary.name}: {primary_down_reason}")
            if report.symbols_checked and report.symbols_checked == report.symbols_up_to_date:
                report.status = "up_to_date"
            session.commit()
        finally:
            session.close()
        logger.info(
            "Price refresh %s: target %s, rows %s, errors %d, %.1fs",
            report.status, target, report.rows_added, len(report.errors), report.duration_seconds,
        )
        return report

    def _insert_bar(
        self, session: Session, instrument_id: str, bar: DailyBar, provider: DailyBarProvider
    ) -> tuple[bool, int]:
        real_exists = session.scalar(
            select(func.count())
            .select_from(PriceBar)
            .where(
                PriceBar.instrument_id == instrument_id,
                PriceBar.trade_date == bar.trade_date,
                PriceBar.source != DEMO_SOURCE,
            )
        )
        if real_exists:
            return False, 0
        replaced = session.execute(
            delete(PriceBar).where(
                PriceBar.instrument_id == instrument_id,
                PriceBar.trade_date == bar.trade_date,
                PriceBar.source == DEMO_SOURCE,
            )
        ).rowcount or 0
        session.add(
            PriceBar(
                instrument_id=instrument_id,
                trade_date=bar.trade_date,
                open=bar.open,
                high=bar.high,
                low=bar.low,
                close=bar.close,
                volume=bar.volume,
                adjusted=provider.adjusted,
                source=provider.name,
                ingested_at=datetime.now(timezone.utc),
            )
        )
        session.flush()
        return True, replaced


def build_default_service() -> PriceRefreshService:
    """Service wired to the real database and configured providers."""
    from app.db.session import sync_session_factory
    from app.services.market.providers.angel import AngelOneProvider
    from app.services.market.providers.yahoo import YahooFinanceProvider

    return PriceRefreshService(
        session_factory=sync_session_factory,
        primary=AngelOneProvider(),
        fallback=YahooFinanceProvider(),
    )


_default_service: PriceRefreshService | None = None


def get_default_service() -> PriceRefreshService:
    """Process-wide service so the Angel One session (in memory) is reused across runs."""
    global _default_service
    if _default_service is None:
        _default_service = build_default_service()
    return _default_service
