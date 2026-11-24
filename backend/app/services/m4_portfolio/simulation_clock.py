"""M4.7 Simulation Clock & Date Resolver.

Central time-guard function get_view_date(portfolio) is the authoritative resolver
for "what day is it" for any portfolio.
- In LIVE_PRACTICE mode: returns the latest available data date.
- In REPLAY mode: strictly returns portfolio.sim_date.
"""

from datetime import date, datetime
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.portfolio import Portfolio, PortfolioMode
from app.models.market import PriceBar


def get_view_date(portfolio: Portfolio, session: Session | None = None) -> date:
    """Returns the effective simulation view date for a portfolio.

    This is the SINGLE AUTHORITATIVE function that all readers must use to
    determine the as-of horizon. Under REPLAY mode, it prevents look-ahead
    by returning portfolio.sim_date.
    """
    if portfolio.mode == PortfolioMode.REPLAY or str(portfolio.mode) == "REPLAY":
        if portfolio.sim_date:
            if isinstance(portfolio.sim_date, str):
                return datetime.strptime(portfolio.sim_date, "%Y-%m-%d").date()
            return portfolio.sim_date
        if portfolio.sim_start:
            if isinstance(portfolio.sim_start, str):
                return datetime.strptime(portfolio.sim_start, "%Y-%m-%d").date()
            return portfolio.sim_start
        return date(2022, 1, 3)

    # In LIVE_PRACTICE mode, resolve to latest available price bar in database
    if session is not None:
        max_dt = session.scalar(select(func.max(PriceBar.trade_date)))
        if max_dt:
            return max_dt

    return date(2026, 11, 20)


def get_view_date_str(portfolio: Portfolio, session: Session | None = None) -> str:
    """Returns ISO format YYYY-MM-DD string of get_view_date."""
    return get_view_date(portfolio, session).isoformat()
