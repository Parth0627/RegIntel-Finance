"""Compare price chart: adjusted bars first, unadjusted broker bars only where no adjusted ones exist."""

from datetime import date, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.models.instruments import Instrument
from app.models.market import PriceBar
from app.services.market.compare_service import CompareService

END = date(2026, 11, 25)


def weekdays(n: int, end: date = END) -> list[date]:
    out, d = [], end
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d)
        d -= timedelta(days=1)
    return sorted(out)


DAYS = weekdays(40)
LAST_ADJUSTED = DAYS[-4]


def bar(inst: str, d: date, close: str, source: str, adjusted: bool) -> PriceBar:
    c = Decimal(close)
    return PriceBar(instrument_id=inst, trade_date=d, open=c, high=c, low=c, close=c,
                    volume=10, adjusted=adjusted, source=source)


@pytest.fixture
def session():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine, expire_on_commit=False)()
    s.add_all([
        Instrument(instrument_id="i-old", symbol="OLDCO", name="Old Co", isin="INE000000001", exchange="NSE"),
        Instrument(instrument_id="i-new", symbol="NEWCO", name="New Co", isin="", exchange="NSE"),
    ])
    # Old stock: adjusted history up to LAST_ADJUSTED, then three newer Angel One days
    for d in DAYS[:-3]:
        s.add(bar("i-old", d, "100", "yfinance", True))
    for d in DAYS[-3:]:
        s.add(bar("i-old", d, "110", "angel", False))
    # An unadjusted bar on a day that also has an adjusted one: must be ignored
    s.add(bar("i-old", LAST_ADJUSTED, "50", "angel", False))
    # New stock: only unadjusted Angel One bars, plus a demo bar that must never be charted
    for d in DAYS:
        s.add(bar("i-new", d, "200", "angel", False))
    s.add(bar("i-new", DAYS[0] - timedelta(days=1), "1", "demo-seed", True))
    s.commit()
    return s


def test_stock_with_only_unadjusted_prices_is_charted_with_a_note(session):
    res = CompareService(session).get_rebased_prices(["i-old", "i-new"], "1M")
    assert res.trading_days >= 20
    assert res.adjusted is False
    assert any(n.startswith("NEWCO: prices from Angel One, not adjusted") for n in res.notes)


def test_recent_unadjusted_days_are_appended_after_adjusted_history(session):
    res = CompareService(session).get_rebased_prices(["i-old", "i-new"], "1M")
    assert res.end_date == END.isoformat()
    assert res.points[-1].raw_close["i-old"] == Decimal("110.00")
    assert any(n.startswith("OLDCO: the latest days come from Angel One") for n in res.notes)


def test_adjusted_bar_wins_where_both_exist(session):
    res = CompareService(session).get_rebased_prices(["i-old", "i-new"], "1M")
    by_date = {p.trade_date: p for p in res.points}
    assert by_date[LAST_ADJUSTED.isoformat()].raw_close["i-old"] == Decimal("100.00")


def test_stray_adjusted_bar_does_not_cut_an_unadjusted_history(session):
    # A single gap-filled Yahoo bar in the middle of an Angel One series
    stray = DAYS[20]
    session.query(PriceBar).filter(PriceBar.instrument_id == "i-new", PriceBar.trade_date == stray).delete()
    session.add(bar("i-new", stray, "200", "yfinance", True))
    session.commit()
    res = CompareService(session).get_rebased_prices(["i-new"], "3M")
    dates = [p.trade_date for p in res.points]
    assert dates[0] == DAYS[0].isoformat()
    assert stray.isoformat() in dates  # gap filled by the adjusted bar
    assert len(dates) == len(DAYS)


def test_demo_bars_are_never_charted(session):
    res = CompareService(session).get_rebased_prices(["i-new"], "3M")
    assert all(p.raw_close["i-new"] == Decimal("200.00") for p in res.points)


def test_all_adjusted_keeps_adjusted_flag_and_no_note(session):
    session.query(PriceBar).filter(PriceBar.instrument_id == "i-old", PriceBar.source == "angel").delete()
    session.commit()
    res = CompareService(session).get_rebased_prices(["i-old"], "1M")
    assert res.adjusted is True
    assert not any("Angel One" in n for n in res.notes)
