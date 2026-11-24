"""Market Overview, Sectors, and Movers Endpoints (M2.7)."""

from decimal import Decimal
from typing import Annotated
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.envelope import ResponseEnvelope, ok_response
from app.db.session import get_sync_db
from app.schemas.market_dashboard import (
    DashboardUniverse,
    MarketMoversResponseData,
    MarketOverviewResponseData,
    ReturnWindow,
    SectorsResponseData,
)
from app.services.market.dashboard_service import MarketDashboardService

router = APIRouter(prefix="/market", tags=["market"])


@router.get("/overview", response_model=ResponseEnvelope[MarketOverviewResponseData])
def get_market_overview(
    db: Annotated[Session, Depends(get_sync_db)],
) -> ResponseEnvelope[MarketOverviewResponseData]:
    """Retrieves index levels and returns for Nifty 50, Smallcap 250, and Sensex."""
    svc = MarketDashboardService(db)
    res = svc.get_market_overview()
    return ok_response(data=res)


@router.get("/sectors", response_model=ResponseEnvelope[SectorsResponseData])
def get_market_sectors(
    db: Annotated[Session, Depends(get_sync_db)],
    universe: str = Query(default="nifty500", description="Constituent universe: nifty500, smallcap250, microcap250"),
    window: str = Query(default="1D", description="Return window: 1D, 1W, 1M, 1Y"),
) -> ResponseEnvelope[SectorsResponseData]:
    """Computes median returns and constituent counts grouped by industry sector."""
    svc = MarketDashboardService(db)
    res = svc.get_sectors(universe=universe, window=window)
    return ok_response(data=res)


@router.get("/movers", response_model=ResponseEnvelope[MarketMoversResponseData])
def get_market_movers(
    db: Annotated[Session, Depends(get_sync_db)],
    universe: str = Query(default="smallcap250", description="Constituent universe"),
    window: str = Query(default="1D", description="Return window: 1D, 1W, 1M, 1Y"),
    min_traded_value: Decimal | None = Query(default=None, description="Optional minimum daily traded value cutoff in INR Cr"),
) -> ResponseEnvelope[MarketMoversResponseData]:
    """Computes top gainers and decliners with bottom-20% liquidity exclusion."""
    svc = MarketDashboardService(db)
    res = svc.get_movers(universe=universe, window=window, min_traded_value=min_traded_value)
    return ok_response(data=res)
