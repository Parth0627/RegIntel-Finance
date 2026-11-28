"""Truthful market data status for the status bar and the admin Data sources page.

Chip states:
- green: provider configured and its last successful run finished after the last completed
  trading day closed (16:30 IST), so it covers the latest trading day
- amber: configured but stale, never run, or the last run failed
- grey: disabled or not configured (``reason`` explains why)
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.market import ProviderRun
from app.services.market.calendar import EOD_COMPLETE_AFTER, IST, TradingCalendar
from app.services.market.price_refresh import latest_real_bar_date
from app.services.market.providers.base import DailyBarProvider


def _aware(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def provider_chip(
    session: Session,
    provider: DailyBarProvider,
    role: str,
    target_close: datetime,
) -> dict:
    configured, reason = provider.is_configured()
    runs = list(
        session.execute(
            select(ProviderRun)
            .where(ProviderRun.provider == provider.name)
            .order_by(ProviderRun.started.desc())
            .limit(20)
        ).scalars()
    )
    last = runs[0] if runs else None
    last_ok = next((r for r in runs if r.ok), None)
    last_ok_finished = _aware(last_ok.finished) if last_ok else None

    if not configured:
        state = "grey"
    elif last is not None and not last.ok:
        state = "amber"
        reason = f"Last run failed: {(last.error or 'unknown error').split(';')[0][:120]}"
    elif last_ok_finished is not None and last_ok_finished >= target_close:
        state = "green"
        reason = "Up to date for the last completed trading day"
    else:
        state = "amber"
        reason = "No successful refresh since the last trading day closed" if last_ok else "Never run"

    return {
        "name": provider.name,
        "label": provider.label,
        "role": role,
        "state": state,
        "reason": reason,
        "configured": configured,
        "last_run_at": _aware(last.started).isoformat() if last else None,
        "last_run_ok": last.ok if last else None,
        "last_rows": last.rows if last else None,
        "last_error": (last.error or None) if last else None,
        "last_success_at": last_ok_finished.isoformat() if last_ok_finished else None,
    }


def build_market_status(
    session: Session,
    primary: DailyBarProvider,
    fallback: DailyBarProvider,
    calendar: TradingCalendar | None = None,
    clock: Callable[[], datetime] | None = None,
    scheduler_enabled: bool = False,
) -> dict:
    cal = calendar or TradingCalendar()
    now = (clock or (lambda: datetime.now(timezone.utc)))()
    now_ist = now.astimezone(IST)
    target = cal.last_completed_trading_day(now)
    target_close = datetime.combine(target, EOD_COMPLETE_AFTER, tzinfo=IST)
    prices_as_of = latest_real_bar_date(session)
    behind = cal.trading_days_behind(prices_as_of, now)
    is_open = cal.is_market_open(now)
    return {
        "now_ist": now_ist.isoformat(timespec="minutes"),
        "market_open": is_open,
        "market_status_text": "Indian Markets Open (NSE/BSE)" if is_open else "Indian Markets Closed",
        "last_completed_trading_day": target.isoformat(),
        "prices_as_of": prices_as_of.isoformat() if prices_as_of else None,
        "trading_days_behind": behind,
        "is_stale": prices_as_of is None or behind >= 1,
        "holiday_calendar_loaded": cal.holidays_loaded(now_ist.year),
        "scheduler_enabled": scheduler_enabled,
        "providers": [
            provider_chip(session, primary, "primary", target_close),
            provider_chip(session, fallback, "fallback", target_close),
        ],
    }


def recent_runs(session: Session, limit: int = 20) -> list[dict]:
    runs = session.execute(select(ProviderRun).order_by(ProviderRun.started.desc()).limit(limit)).scalars()
    out = []
    for r in runs:
        started, finished = _aware(r.started), _aware(r.finished)
        out.append(
            {
                "run_id": r.run_id,
                "provider": r.provider,
                "started": started.isoformat() if started else None,
                "finished": finished.isoformat() if finished else None,
                "duration_seconds": round((finished - started).total_seconds(), 1) if started and finished else None,
                "ok": r.ok,
                "rows": r.rows,
                "error": r.error,
            }
        )
    return out
