"""Ingest real daily adjusted price history for every instrument in the universe.

Source: Yahoo Finance (NSE tickers with the ``.NS`` suffix) via the ``yfinance`` package.
Data is free and end-of-day, usually delayed by about one trading session.

Behaviour:
- Fetches up to ``--years`` (default 5) of daily bars per instrument.
- Upserts into ``price_bar`` with ``source='yfinance'``. Real bars replace any
  synthetic ``demo-seed`` bar on the same (instrument, date).
- Never invents data: a ticker that returns nothing is reported and skipped.

Usage (needs network access):
    PYTHONPATH=backend python -m app.scripts.ingest_price_history [--years 5] [--symbols TCS WAAREEENER]
"""

from __future__ import annotations

import argparse
import logging
import math
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import delete, select

from app.db.session import sync_session_factory
from app.models.instruments import Instrument
from app.models.market import PriceBar

logger = logging.getLogger("ingest_price_history")

SOURCE = "yfinance"

# NSE symbols whose Yahoo ticker differs from "<SYMBOL>.NS"
TICKER_OVERRIDES: dict[str, str] = {
    "NIFTY 50": "^NSEI",
    "KVB": "KARURVYSYA.NS",
    "TATAMOTORS": "TMCV.NS",
    "CENTURYTEX": "ABREL.NS",
}


def yahoo_ticker(symbol: str) -> str:
    return TICKER_OVERRIDES.get(symbol, f"{symbol}.NS")


def _dec(v: float) -> Decimal:
    return Decimal(str(round(float(v), 4)))


def ingest(years: int = 5, symbols: list[str] | None = None) -> dict[str, int]:
    import yfinance as yf  # imported lazily: optional dependency, network only

    session = sync_session_factory()
    report: dict[str, int] = {}
    try:
        stmt = select(Instrument).where(Instrument.is_active.is_(True))
        if symbols:
            stmt = stmt.where(Instrument.symbol.in_(symbols))
        instruments = list(session.execute(stmt).scalars().all())

        for inst in instruments:
            ticker = yahoo_ticker(inst.symbol)
            try:
                df = yf.download(
                    ticker,
                    period=f"{years}y",
                    interval="1d",
                    auto_adjust=True,
                    progress=False,
                    multi_level_index=False,
                )
            except Exception as exc:  # network / provider error
                logger.warning("%s (%s): download failed: %s", inst.symbol, ticker, exc)
                report[inst.symbol] = 0
                continue

            if df is None or df.empty:
                logger.warning("%s (%s): no data returned", inst.symbol, ticker)
                report[inst.symbol] = 0
                continue

            df = df.dropna(subset=["Close"])
            rows: list[PriceBar] = []
            now = datetime.now(timezone.utc)
            for ts, r in df.iterrows():
                close = float(r["Close"])
                if math.isnan(close) or close <= 0:
                    continue
                rows.append(
                    PriceBar(
                        instrument_id=inst.instrument_id,
                        trade_date=ts.date(),
                        open=_dec(r.get("Open", close)),
                        high=_dec(r.get("High", close)),
                        low=_dec(r.get("Low", close)),
                        close=_dec(close),
                        volume=int(r.get("Volume", 0) or 0),
                        adjusted=True,
                        source=SOURCE,
                        ingested_at=now,
                    )
                )

            if not rows:
                report[inst.symbol] = 0
                continue

            # Upsert: drop existing adjusted bars in the fetched window, then insert.
            first, last = rows[0].trade_date, rows[-1].trade_date
            session.execute(
                delete(PriceBar).where(
                    PriceBar.instrument_id == inst.instrument_id,
                    PriceBar.adjusted.is_(True),
                    PriceBar.trade_date >= first,
                    PriceBar.trade_date <= last,
                )
            )
            session.add_all(rows)
            session.commit()
            report[inst.symbol] = len(rows)
            logger.info("%s: %d bars (%s to %s)", inst.symbol, len(rows), first, last)
    finally:
        session.close()
    return report


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--years", type=int, default=5)
    parser.add_argument("--symbols", nargs="*", default=None)
    args = parser.parse_args()

    report = ingest(years=args.years, symbols=args.symbols)
    ok = {k: v for k, v in report.items() if v > 0}
    missing = sorted(k for k, v in report.items() if v == 0)
    print(f"\nIngested {sum(ok.values())} bars for {len(ok)}/{len(report)} instruments.")
    if missing:
        print(f"No data for {len(missing)}: {', '.join(missing)}")


if __name__ == "__main__":
    main()
