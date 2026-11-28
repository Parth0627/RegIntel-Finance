"""Price statistics computed only from real end-of-day bars (never ``demo-seed``).

Used by the Markets dashboard and the compare table so user-facing figures come from
actual price history. Returns ``None`` when there is not enough real history.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.market import PriceBar

DEMO_SOURCE = "demo-seed"

WINDOW_DAYS: dict[str, int] = {"1W": 7, "1M": 30, "1Y": 365}


@dataclass(frozen=True)
class Series:
    """Ascending (date, close, volume) points, one per trading day."""

    points: list[tuple[date, float, int]]

    @property
    def last(self) -> tuple[date, float, int] | None:
        return self.points[-1] if self.points else None

    def close_on_or_before(self, d: date) -> float | None:
        prior = [p for p in self.points if p[0] <= d]
        return prior[-1][1] if prior else None


def load_series(session: Session, instrument_ids: list[str], since: date | None = None) -> dict[str, Series]:
    """Real bars for many instruments in one query, one point per (instrument, date)."""
    if not instrument_ids:
        return {}
    stmt = (
        select(PriceBar.instrument_id, PriceBar.trade_date, PriceBar.close, PriceBar.volume)
        .where(PriceBar.instrument_id.in_(instrument_ids), PriceBar.source != DEMO_SOURCE)
        .order_by(PriceBar.instrument_id, PriceBar.trade_date)
    )
    if since is not None:
        stmt = stmt.where(PriceBar.trade_date >= since)
    grouped: dict[str, dict[date, tuple[float, int]]] = {}
    for inst_id, d, close, vol in session.execute(stmt):
        grouped.setdefault(inst_id, {})[d] = (float(close), int(vol or 0))
    return {k: Series(sorted((d, c, v) for d, (c, v) in pts.items())) for k, pts in grouped.items()}


def _pct(new: float, old: float | None) -> Decimal | None:
    if old is None or old <= 0:
        return None
    return Decimal(str(round((new / old - 1.0) * 100.0, 2)))


def window_return(s: Series, window: str) -> Decimal | None:
    """1D: last vs previous bar. 1W/1M/1Y: last vs close on or before last date minus N days."""
    if len(s.points) < 2:
        return None
    last_d, last_c, _ = s.points[-1]
    w = window.upper()
    if w == "1D":
        return _pct(last_c, s.points[-2][1])
    days = WINDOW_DAYS.get(w)
    if days is None:
        return None
    base_date = last_d - timedelta(days=days)
    if s.points[0][0] > base_date:
        return None  # not enough history
    return _pct(last_c, s.close_on_or_before(base_date))


def avg_traded_value_cr(s: Series, sessions: int = 20) -> Decimal | None:
    recent = s.points[-sessions:]
    if not recent:
        return None
    avg = sum(c * v for _, c, v in recent) / len(recent)
    return Decimal(str(round(avg / 1e7, 2)))


def volatility_1y(s: Series) -> Decimal | None:
    """Annualised standard deviation of daily log returns over the last 252 sessions, in percent."""
    pts = s.points[-253:]
    if len(pts) < 60:
        return None
    rets = [math.log(pts[i][1] / pts[i - 1][1]) for i in range(1, len(pts)) if pts[i - 1][1] > 0]
    if len(rets) < 2:
        return None
    mean = sum(rets) / len(rets)
    var = sum((r - mean) ** 2 for r in rets) / (len(rets) - 1)
    return Decimal(str(round(math.sqrt(var) * math.sqrt(252) * 100.0, 1)))


def cagr(s: Series, years: int) -> Decimal | None:
    last = s.last
    if last is None:
        return None
    base_date = last[0] - timedelta(days=365 * years)
    if s.points[0][0] > base_date:
        return None
    base = s.close_on_or_before(base_date)
    if not base or base <= 0:
        return None
    return Decimal(str(round(((last[1] / base) ** (1.0 / years) - 1.0) * 100.0, 1)))


def beta_vs(s: Series, index: Series, sessions: int = 250) -> Decimal | None:
    """Beta of daily simple returns against an index over the last `sessions` common days."""
    idx = {d: c for d, c, _ in index.points}
    common = [(d, c, idx[d]) for d, c, _ in s.points if d in idx][-(sessions + 1):]
    if len(common) < 61:
        return None
    rs, ri = [], []
    for (_, c0, i0), (_, c1, i1) in zip(common, common[1:]):
        if c0 > 0 and i0 > 0:
            rs.append(c1 / c0 - 1.0)
            ri.append(i1 / i0 - 1.0)
    if len(ri) < 60:
        return None
    mi, ms = sum(ri) / len(ri), sum(rs) / len(rs)
    var = sum((x - mi) ** 2 for x in ri)
    if var <= 0:
        return None
    cov = sum((a - ms) * (b - mi) for a, b in zip(rs, ri))
    return Decimal(str(round(cov / var, 2)))


def max_drawdown(s: Series, years: int = 3) -> Decimal | None:
    """Largest peak-to-trough fall in percent (a positive number) over the last `years`.

    None when the stored history does not reach back that far (e.g. a recent listing)."""
    last = s.last
    if last is None:
        return None
    start = last[0] - timedelta(days=365 * years)
    if s.points[0][0] > start + timedelta(days=10):
        return None
    peak, worst = 0.0, 0.0
    for d, c, _ in s.points:
        if d < start:
            continue
        peak = max(peak, c)
        if peak > 0:
            worst = max(worst, (peak - c) / peak)
    return Decimal(str(round(worst * 100.0, 1)))


def range_52w_position(s: Series) -> Decimal | None:
    last = s.last
    if last is None:
        return None
    window = [c for d, c, _ in s.points if d > last[0] - timedelta(days=365)]
    lo, hi = min(window), max(window)
    if hi <= lo:
        return None
    return Decimal(str(round((last[1] - lo) / (hi - lo) * 100.0, 1)))
