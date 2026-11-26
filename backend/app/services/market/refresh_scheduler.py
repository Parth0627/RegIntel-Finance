"""In-process scheduler for the daily price refresh (runs inside the API process).

Enabled only when PRICE_REFRESH_ENABLED=true. On startup it catches up if real prices are
older than the last completed trading day; afterwards it checks every 10 minutes and runs
once the trading day has closed (16:45 IST or later). Failed attempts are retried at most
once an hour. Nothing runs unless the API process is running.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, time, timedelta, timezone

from app.services.market.calendar import IST, TradingCalendar

logger = logging.getLogger("regintel.market.scheduler")

CHECK_EVERY_SECONDS = 600
RUN_AFTER = time(16, 45)
RETRY_AFTER = timedelta(hours=1)


def refresh_due(latest: object, now: datetime, cal: TradingCalendar, last_attempt: datetime | None) -> bool:
    """True when real prices are behind the last completed trading day and we may try now."""
    target = cal.last_completed_trading_day(now)
    if latest is not None and latest >= target:
        return False
    now_ist = now.astimezone(IST)
    # On the target day itself, wait until 16:45 IST so providers have published the close.
    if now_ist.date() == target and now_ist.time() < RUN_AFTER:
        return False
    if last_attempt is not None and now - last_attempt < RETRY_AFTER:
        return False
    return True


async def run_scheduler() -> None:
    from app.db.session import sync_session_factory
    from app.services.market.price_refresh import get_default_service, latest_real_bar_date

    cal = TradingCalendar()
    last_attempt: datetime | None = None
    logger.info("Price refresh scheduler started (checks every %ds)", CHECK_EVERY_SECONDS)
    while True:
        try:
            now = datetime.now(timezone.utc)
            with sync_session_factory() as session:
                latest = latest_real_bar_date(session)
            if refresh_due(latest, now, cal, last_attempt):
                last_attempt = now
                report = await asyncio.to_thread(get_default_service().run)
                logger.info("Scheduled price refresh finished: %s", report.status)
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # keep the loop alive; never log secrets
            logger.warning("Scheduled price refresh failed: %s", type(exc).__name__)
        await asyncio.sleep(CHECK_EVERY_SECONDS)
