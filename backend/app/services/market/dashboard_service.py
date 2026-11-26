"""Market Dashboard computation service for Module 2.7.

Strictly reads stored database records without live scraping or forward-looking predictions.
All figures come from real end-of-day price bars (``demo-seed`` bars are ignored).
Indices without stored price history are reported as not available instead of invented.
"""

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.instruments import Instrument, SizeBucket
from app.schemas.market_dashboard import (
    IndexOverview,
    MarketMoversResponseData,
    MarketOverviewResponseData,
    MarketStatus,
    SectorPerformance,
    SectorsResponseData,
    StockMover,
)
from app.services.market.calendar import TradingCalendar
from app.services.market.coverage import build_coverage
from app.services.market.price_refresh import latest_real_bar_date
from app.services.market.real_prices import Series, avg_traded_value_cr, load_series, window_return

LIQUIDITY_DISCLAIMER = (
    "Note: Smaller capitalization stocks can exhibit substantial price volatility on relatively light trading volumes. "
    "The thinnest 20% of stocks by traded value have been excluded to mitigate illiquidity skew."
)

# Index rows shown on the dashboard: (symbol in instrument table, display name)
DASHBOARD_INDICES: list[tuple[str, str]] = [
    ("NIFTY 50", "NIFTY 50 Index"),
    ("NIFTY SMLCAP 250", "Nifty Smallcap 250 Index"),
    ("SENSEX", "BSE SENSEX 30 Index"),
]
INDEX_SYMBOLS = {sym for sym, _ in DASHBOARD_INDICES}
HISTORY_DAYS = 400  # enough for 1Y windows


def compute_median(values: list[Decimal]) -> Decimal:
    """Computes exact mathematical median for a list of Decimals."""
    if not values:
        return Decimal("0.00")
    sorted_vals = sorted(values)
    n = len(sorted_vals)
    mid = n // 2
    if n % 2 == 1:
        return sorted_vals[mid]
    return ((sorted_vals[mid - 1] + sorted_vals[mid]) / Decimal("2")).quantize(Decimal("0.01"))


class MarketDashboardService:
    """Service computing institutional market statistics, medians, and movers."""

    def __init__(self, session: Session, calendar: TradingCalendar | None = None) -> None:
        self.session = session
        self.calendar = calendar or TradingCalendar()

    def get_market_status(self) -> MarketStatus:
        """Market session from the NSE calendar (IST) and the latest real end-of-day date."""
        now_utc = datetime.now(timezone.utc)
        is_open = self.calendar.is_market_open(now_utc)
        status_text = "Markets Open (NSE/BSE)" if is_open else "Markets Closed"
        last_real = latest_real_bar_date(self.session)
        return MarketStatus(
            is_open=is_open,
            status_text=status_text,
            as_of=now_utc.isoformat(),
            last_eod=last_real.isoformat() if last_real else "",
        )

    def _since(self) -> date:
        latest = latest_real_bar_date(self.session) or datetime.now(timezone.utc).date()
        return latest - timedelta(days=HISTORY_DAYS)

    def get_market_overview(self) -> MarketOverviewResponseData:
        """Index levels and changes from stored real bars; unavailable indices are labelled."""
        status = self.get_market_status()
        by_symbol = {
            i.symbol: i
            for i in self.session.execute(
                select(Instrument).where(Instrument.symbol.in_(list(INDEX_SYMBOLS)))
            ).scalars()
        }
        series = load_series(self.session, [i.instrument_id for i in by_symbol.values()], self._since())

        indices: list[IndexOverview] = []
        for sym, name in DASHBOARD_INDICES:
            inst = by_symbol.get(sym)
            s = series.get(inst.instrument_id) if inst else None
            if s is None or s.last is None:
                indices.append(
                    IndexOverview(
                        symbol=sym,
                        name=name,
                        available=False,
                        note="No stored price history for this index yet.",
                    )
                )
                continue
            last_d, last_c, _ = s.last
            indices.append(
                IndexOverview(
                    symbol=sym,
                    name=name,
                    level=Decimal(str(round(last_c, 2))),
                    change_1d=window_return(s, "1D"),
                    change_1w=window_return(s, "1W"),
                    change_1m=window_return(s, "1M"),
                    change_1y=window_return(s, "1Y"),
                    as_of_date=last_d.isoformat(),
                    source="End-of-day price history",
                )
            )

        return MarketOverviewResponseData(
            market_status=status,
            indices=indices,
            as_of=datetime.now(timezone.utc).isoformat(),
        )

    def _get_instruments_for_universe(self, universe: str) -> list[Instrument]:
        stmt = select(Instrument).where(Instrument.symbol.notin_(list(INDEX_SYMBOLS)))
        u_clean = universe.lower().replace("-", "").replace(" ", "").replace("_", "")
        filtered = stmt
        if u_clean in ("smallcap250", "smallcap", "small"):
            filtered = stmt.where(Instrument.size_bucket == SizeBucket.SMALL.value)
        elif u_clean in ("microcap250", "microcap", "micro"):
            filtered = stmt.where(Instrument.size_bucket == SizeBucket.MICRO.value)
        elif u_clean in ("midcap150", "midcap", "mid"):
            filtered = stmt.where(Instrument.size_bucket == SizeBucket.MID.value)
        elif u_clean in ("largecap", "nifty100", "large"):
            filtered = stmt.where(Instrument.size_bucket == SizeBucket.LARGE.value)
        elif u_clean in ("nifty500", "500"):
            filtered = stmt.where(
                Instrument.size_bucket.in_(
                    [SizeBucket.LARGE.value, SizeBucket.MID.value, SizeBucket.SMALL.value]
                )
            )

        instruments = list(self.session.execute(filtered).scalars().all())
        # If no universe filter or empty, return all instruments (indices excluded)
        if not instruments:
            instruments = list(self.session.execute(stmt).scalars().all())
        return instruments

    def _returns_for(
        self, instruments: list[Instrument], window: str
    ) -> list[tuple[Instrument, Decimal, Series]]:
        series = load_series(self.session, [i.instrument_id for i in instruments], self._since())
        out: list[tuple[Instrument, Decimal, Series]] = []
        for inst in instruments:
            s = series.get(inst.instrument_id)
            if s is None:
                continue
            ret = window_return(s, window)
            if ret is None:
                continue  # not enough real history for this window
            out.append((inst, ret, s))
        return out

    def get_sectors(
        self,
        universe: str = "nifty500",
        window: str = "1D",
    ) -> SectorsResponseData:
        """Computes constituent counts and exact median return grouped by sector."""
        instruments = self._get_instruments_for_universe(universe)
        sector_map: dict[str, list[Decimal]] = {}
        coverage = build_coverage(self.session, instruments)

        for inst, ret, _ in self._returns_for(instruments, window):
            sec = coverage[inst.instrument_id].sector_group
            sector_map.setdefault(sec, []).append(ret)

        performances: list[SectorPerformance] = []
        for sec, returns in sector_map.items():
            if not returns:
                continue
            med = compute_median(returns)
            mean = (sum(returns) / Decimal(str(len(returns)))).quantize(Decimal("0.01"))
            pos = sum(1 for r in returns if r > 0)
            neg = sum(1 for r in returns if r < 0)

            performances.append(
                SectorPerformance(
                    sector=sec,
                    constituent_count=len(returns),
                    median_return=med,
                    mean_return=mean,
                    positive_count=pos,
                    negative_count=neg,
                )
            )

        # Sort descending by median return
        performances.sort(key=lambda x: x.median_return, reverse=True)

        return SectorsResponseData(
            universe=universe,
            window=window,
            sectors=performances,
            as_of=datetime.now(timezone.utc).isoformat(),
        )

    def get_movers(
        self,
        universe: str = "smallcap250",
        window: str = "1D",
        min_traded_value: Decimal | None = None,
        limit: int = 8,
    ) -> MarketMoversResponseData:
        """Computes top gainers and decliners with liquidity cutoff filtering."""
        instruments = self._get_instruments_for_universe(universe)
        total_count = len(instruments)

        coverage = build_coverage(self.session, instruments)
        items: list[tuple[Instrument, Decimal, Decimal, Decimal]] = []
        for inst, ret, s in self._returns_for(instruments, window):
            traded_val = avg_traded_value_cr(s) or Decimal("0.00")
            last_price = Decimal(str(round(s.points[-1][1], 2)))
            items.append((inst, ret, traded_val, last_price))

        # Determine liquidity threshold
        all_traded = [t[2] for t in items]
        if min_traded_value is not None:
            threshold = min_traded_value
        else:
            # Default: 20th percentile cutoff
            if all_traded:
                sorted_vals = sorted(all_traded)
                p20_idx = int(len(sorted_vals) * 0.20)
                threshold = sorted_vals[p20_idx]
            else:
                threshold = Decimal("1.00")

        # Filter out illiquid stocks
        liquid_items = [item for item in items if item[2] >= threshold]

        # Sort by return
        liquid_items.sort(key=lambda x: x[1], reverse=True)

        def to_mover(inst: Instrument, ret: Decimal, tv: Decimal, price: Decimal) -> StockMover:
            return StockMover(
                instrument_id=inst.instrument_id,
                symbol=inst.symbol,
                name=inst.name,
                sector=coverage[inst.instrument_id].sector_group,
                size_bucket=inst.size_bucket,
                return_pct=ret,
                avg_traded_value_cr=tv,
                last_price=price,
                is_covered=coverage[inst.instrument_id].has_filing_data,
            )

        gainers = [to_mover(*item) for item in liquid_items[:limit]]
        decliners = [to_mover(*item) for item in reversed(liquid_items[-limit:])]

        return MarketMoversResponseData(
            universe=universe,
            window=window,
            min_traded_value_cr=threshold,
            liquidity_filter_note=LIQUIDITY_DISCLAIMER,
            gainers=gainers,
            decliners=decliners,
            total_universe_count=total_count,
            filtered_count=len(liquid_items),
            as_of=datetime.now(timezone.utc).isoformat(),
        )
