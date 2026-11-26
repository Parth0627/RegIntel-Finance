"""Refresh end-of-day prices for missing trading days (idempotent).

Primary source: Angel One (BROKER_PROVIDER=angel). Fallback for gaps: Yahoo Finance (unofficial)
when MARKET_DATA_FALLBACK=yfinance. Running it twice adds nothing.

Usage:
    PYTHONPATH=backend python -m app.scripts.refresh_prices                 # all active instruments
    PYTHONPATH=backend python -m app.scripts.refresh_prices --symbols TCS INFY
    PYTHONPATH=backend python -m app.scripts.refresh_prices --dry-run       # show missing days only
"""

from __future__ import annotations

import argparse
import json
import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import select


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--symbols", nargs="*", help="Limit to these NSE symbols")
    parser.add_argument("--dry-run", action="store_true", help="List missing trading days; no network calls")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

    from app.db.session import sync_session_factory
    from app.models.instruments import Instrument
    from app.services.market.calendar import TradingCalendar
    from app.services.market.price_refresh import NO_HISTORY_LOOKBACK_DAYS, build_default_service, latest_real_bar_date

    if args.dry_run:
        cal = TradingCalendar()
        target = cal.last_completed_trading_day(datetime.now(timezone.utc))
        with sync_session_factory() as s:
            stmt = select(Instrument).where(Instrument.is_active.is_(True)).order_by(Instrument.symbol)
            if args.symbols:
                stmt = stmt.where(Instrument.symbol.in_([x.upper() for x in args.symbols]))
            out = {}
            for inst in s.execute(stmt).scalars():
                last = latest_real_bar_date(s, inst.instrument_id)
                start = last or (target - timedelta(days=NO_HISTORY_LOOKBACK_DAYS))
                missing = cal.trading_days_between(start, target)
                if missing:
                    out[inst.symbol] = {"last_real": str(last), "missing": [d.isoformat() for d in missing]}
        print(json.dumps({"target_date": target.isoformat(), "instruments_behind": out}, indent=2))
        return

    report = build_default_service().run(symbols=args.symbols)
    print(json.dumps(report.as_dict(), indent=2))


if __name__ == "__main__":
    main()
