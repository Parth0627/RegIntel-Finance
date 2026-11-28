"""Comparison and Parameter Scorecard API Endpoints (M2.3 & M2.4)."""

from typing import Annotated
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field

from app.core.envelope import ResponseEnvelope, ok_response
from app.db.session import get_sync_db
from app.schemas.compare import (
    ComparePricesResponseData,
    CompareRequest,
    CompareResponseData,
    CompareShareholdingResponseData,
    ParameterTier,
)
from app.schemas.llm import SummaryResponseData
from app.services.llm.summary_service import SummaryService
from app.services.market.compare_service import CompareService
from app.api.deps_auth import SummaryUser, public

router = APIRouter(prefix="/compare", tags=["compare"])
summary_service = SummaryService()


class CompareSummaryRequest(BaseModel):
    instrument_ids: list[str] = Field(..., min_length=1, max_length=12)
    tier: ParameterTier = Field(default=ParameterTier.BEGINNER)
    force_refresh: bool = Field(default=False)


@router.post("", response_model=ResponseEnvelope[CompareResponseData], dependencies=[Depends(public)])
def compare_stocks(
    req: CompareRequest,
    db: Annotated[Session, Depends(get_sync_db)],
) -> ResponseEnvelope[CompareResponseData]:
    """Compares 2 to 12 instruments parameter-by-parameter across Beginner/Expert tiers."""
    svc = CompareService(db)
    res = svc.compare(req)
    return ok_response(data=res)


@router.post("/summary", response_model=ResponseEnvelope[SummaryResponseData])
async def get_comparison_summary(
    req: CompareSummaryRequest,
    user: SummaryUser,
    db: Annotated[Session, Depends(get_sync_db)],
) -> ResponseEnvelope[SummaryResponseData]:
    """Generates a verified, source-grounded LLM summary for a stock comparison."""
    svc = CompareService(db)
    # If 1 instrument, compare against itself or handle single stock
    compare_req = CompareRequest(
        instrument_ids=req.instrument_ids if len(req.instrument_ids) >= 2 else req.instrument_ids * 2,
        tier=req.tier,
    )
    compare_res = svc.compare(compare_req)
    # Deduplicate instruments if single stock duplicated
    if len(req.instrument_ids) == 1:
        compare_res.instruments = [compare_res.instruments[0]]

    summary_res = await summary_service.generate_summary(
        compare_result=compare_res,
        tier=req.tier.value if hasattr(req.tier, "value") else str(req.tier),
        user_id=user.user_id,
        force_refresh=req.force_refresh,
    )
    return ok_response(data=summary_res)


@router.get("/prices", response_model=ResponseEnvelope[ComparePricesResponseData], dependencies=[Depends(public)])
def get_compare_prices(
    instrument_ids: Annotated[list[str], Query(...)],
    db: Annotated[Session, Depends(get_sync_db)],
    range: Annotated[str, Query(description="1M, 3M, 6M, 1Y, 3Y or 5Y")] = "1Y",
) -> ResponseEnvelope[ComparePricesResponseData]:
    """Returns date-aligned, 100.0-rebased historical adjusted close prices."""
    svc = CompareService(db)
    res = svc.get_rebased_prices(instrument_ids, range_key=range)
    return ok_response(data=res)


@router.get("/shareholding", response_model=ResponseEnvelope[CompareShareholdingResponseData], dependencies=[Depends(public)])
def get_compare_shareholding(
    instrument_ids: Annotated[list[str], Query(...)],
    db: Annotated[Session, Depends(get_sync_db)],
) -> ResponseEnvelope[CompareShareholdingResponseData]:
    """Returns standardized shareholding pattern comparison across entities."""
    svc = CompareService(db)
    res = svc.get_compare_shareholding(instrument_ids)
    return ok_response(data=res)
