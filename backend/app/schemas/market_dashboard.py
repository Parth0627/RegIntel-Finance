"""Pydantic contracts for Module 2.7: Market Dashboard."""

from decimal import Decimal
from enum import Enum
from pydantic import BaseModel, Field


class DashboardUniverse(str, Enum):
    NIFTY500 = "nifty500"
    MIDCAP150 = "midcap150"
    SMALLCAP250 = "smallcap250"
    MICROCAP250 = "microcap250"


class ReturnWindow(str, Enum):
    ONE_DAY = "1D"
    ONE_WEEK = "1W"
    ONE_MONTH = "1M"
    ONE_YEAR = "1Y"


class MarketStatus(BaseModel):
    is_open: bool
    status_text: str
    as_of: str
    last_eod: str


class IndexOverview(BaseModel):
    symbol: str
    name: str
    level: Decimal | None = None
    change_1d: Decimal | None = None
    change_1w: Decimal | None = None
    change_1m: Decimal | None = None
    change_1y: Decimal | None = None
    available: bool = True
    as_of_date: str | None = None
    source: str | None = None
    note: str | None = None


class MarketOverviewResponseData(BaseModel):
    market_status: MarketStatus
    indices: list[IndexOverview]
    as_of: str
    data_version: str = "m2-v1"


class SectorPerformance(BaseModel):
    sector: str
    constituent_count: int
    median_return: Decimal
    mean_return: Decimal
    positive_count: int
    negative_count: int


class SectorsResponseData(BaseModel):
    universe: str
    window: str
    sectors: list[SectorPerformance]
    as_of: str
    data_version: str = "m2-v1"


class StockMover(BaseModel):
    instrument_id: str
    symbol: str
    name: str
    sector: str | None = None
    size_bucket: str
    return_pct: Decimal
    avg_traded_value_cr: Decimal
    last_price: Decimal
    is_covered: bool = False


class MarketMoversResponseData(BaseModel):
    universe: str
    window: str
    min_traded_value_cr: Decimal
    liquidity_filter_note: str
    gainers: list[StockMover]
    decliners: list[StockMover]
    total_universe_count: int
    filtered_count: int
    as_of: str
    data_version: str = "m2-v1"
