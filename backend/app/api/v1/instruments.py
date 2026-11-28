"""Stock Universe and Instrument Endpoints (M2.0, M2.3, M2.4)."""

from typing import Annotated
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.envelope import ResponseEnvelope, ok_response
from app.core.errors import NotFoundError
from app.db.session import get_sync_db
from app.models.instruments import Instrument
from app.schemas.compare import CompareRequest, ParameterTier
from app.schemas.llm import SummaryResponseData
from app.services.llm.summary_service import SummaryService
from app.services.market.compare_service import CompareService
from app.services.market.coverage import build_coverage
from app.api.deps_auth import SummaryUser, public

router = APIRouter(prefix="/instruments", tags=["instruments"])
summary_service = SummaryService()


@router.get("", response_model=ResponseEnvelope[list[dict]], dependencies=[Depends(public)])
def list_instruments(
    db: Annotated[Session, Depends(get_sync_db)],
    query: str | None = Query(default=None),
    sector: str | None = Query(default=None),
    size_bucket: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    demo_set: bool = Query(
        default=False,
        description="Only stocks in the demo set: linked to an active company with verified filing data",
    ),
) -> ResponseEnvelope[list[dict]]:
    """Lists or searches instruments in the universe."""
    stmt = select(Instrument)
    if query:
        q_clean = f"%{query.strip().lower()}%"
        stmt = stmt.where(
            (Instrument.name.ilike(q_clean))
            | (Instrument.symbol.ilike(q_clean))
            | (Instrument.isin.ilike(q_clean))
        )
    if sector:
        stmt = stmt.where(Instrument.sector.ilike(f"%{sector.strip()}%"))
    if size_bucket:
        stmt = stmt.where(Instrument.size_bucket == size_bucket.upper())

    if demo_set:
        # Filter before the limit so the result is the demo set, not a cut of the whole universe
        candidates = list(db.execute(stmt.order_by(Instrument.symbol)).scalars().all())
        coverage = build_coverage(db, candidates)
        rows = [r for r in candidates if coverage[r.instrument_id].has_filing_data][:limit]
    else:
        rows = db.execute(stmt.limit(limit)).scalars().all()
        coverage = build_coverage(db, list(rows))
    data = [
        {
            "instrument_id": r.instrument_id,
            "symbol": r.symbol,
            "name": r.name,
            "isin": r.isin,
            "sector": r.sector,
            "industry": r.industry,
            "size_bucket": r.size_bucket.value if hasattr(r.size_bucket, "value") else str(r.size_bucket),
            **coverage[r.instrument_id].as_dict(),
        }
        for r in rows
    ]
    return ok_response(data=data)


@router.get("/{instrument_id}", response_model=ResponseEnvelope[dict], dependencies=[Depends(public)])
def get_instrument(
    instrument_id: str,
    db: Annotated[Session, Depends(get_sync_db)],
) -> ResponseEnvelope[dict]:
    """Retrieves metadata for a single instrument by ID or symbol."""
    inst = db.execute(
        select(Instrument).where(
            (Instrument.instrument_id == instrument_id)
            | (Instrument.symbol.ilike(instrument_id.strip()))
        )
    ).scalar_one_or_none()
    if not inst:
        raise NotFoundError("Instrument", instrument_id)

    cov = build_coverage(db, [inst])[inst.instrument_id]
    data = {
        "instrument_id": inst.instrument_id,
        "symbol": inst.symbol,
        "name": inst.name,
        "isin": inst.isin,
        "sector": inst.sector,
        "industry": inst.industry,
        "size_bucket": inst.size_bucket.value if hasattr(inst.size_bucket, "value") else str(inst.size_bucket),
        "is_active": inst.is_active,
        **cov.as_dict(),
        "has_filing_evidence": cov.has_filing_data,
        "coverage": {
            "has_prices": True,
            "has_fundamentals": True,
            "has_filing_evidence": cov.has_filing_data,
            "freshness": "Daily EOD",
        },
    }
    return ok_response(data=data)


@router.get("/{instrument_id}/summary", response_model=ResponseEnvelope[SummaryResponseData])
async def get_instrument_summary(
    instrument_id: str,
    user: SummaryUser,
    db: Annotated[Session, Depends(get_sync_db)],
    tier: ParameterTier = Query(default=ParameterTier.BEGINNER),
) -> ResponseEnvelope[SummaryResponseData]:
    """Generates an AI-written, source-grounded summary for a single instrument."""
    svc = CompareService(db)
    compare_req = CompareRequest(
        instrument_ids=[instrument_id, instrument_id],
        tier=tier,
    )
    compare_res = svc.compare(compare_req)
    compare_res.instruments = [compare_res.instruments[0]]

    summary_res = await summary_service.generate_summary(
        compare_result=compare_res,
        tier=tier.value if hasattr(tier, "value") else str(tier),
        user_id=user.user_id,
    )
    return ok_response(data=summary_res)
