"""API Endpoints for Virtual Portfolio Simulation (Module 4.2).

Mounts:
- POST /v1/portfolios: Initializes a virtual portfolio with starting cash.
- GET /v1/portfolios/{id}: Retrieves portfolio cash, currency, and active holdings.
- POST /v1/portfolios/{id}/orders: Executes virtual orders with row-locking, idempotency, and append-only ledger audit.
"""

from datetime import date, datetime
import time
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Response, status
from fastapi.responses import HTMLResponse
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.envelope import ResponseEnvelope, ok_response
from app.db.session import get_sync_db
from app.models.portfolio import Holding, LedgerEntry, Order, Portfolio
from app.schemas.portfolio import (
    CreateOrderRequest,
    CreatePortfolioRequest,
    DecisionSnapshotResponse,
    EquityCurvePoint,
    OrderFillResponse,
    OrderItemResponse,
    OrderPreviewRequest,
    OrderPreviewResponse,
    PortfolioAnalyticsResponse,
    PortfolioResponse,
)
from app.schemas.portfolio_attribution import PortfolioAttributionResponse
from app.schemas.portfolio_behaviour import BehaviourAnalyticsResponse, SessionFactPack
from app.schemas.portfolio_debrief import (
    CreateDebriefRequest,
    SessionDebriefResponse,
    SessionDebriefSummaryItem,
)
from app.schemas.portfolio_extras import (
    HindsightStressResponse,
    PracticeGoalsResponse,
    TeacherExportResponse,
)
from app.services.m4_portfolio.analytics_service import PortfolioAnalyticsService
from app.services.m4_portfolio.attribution_service import PortfolioAttributionService
from app.services.m4_portfolio.behaviour_service import PortfolioBehaviourService
from app.services.m4_portfolio.debrief_service import SessionDebriefService
from app.services.m4_portfolio.goals_service import PracticeGoalsService
from app.services.m4_portfolio.order_service import OrderExecutionEngine
from app.services.m4_portfolio.quote_service import DatedQuoteService
from app.services.m4_portfolio.report_service import TeacherExportService
from app.services.m4_portfolio.stress_service import HindsightStressService

router = APIRouter(prefix="/portfolios", tags=["Portfolio Simulation"])


# ---------------------------------------------------------------------------
# Authentication & Ownership Guard
# ---------------------------------------------------------------------------


def verify_portfolio_owner(
    portfolio_id: str,
    db: Annotated[Session, Depends(get_sync_db)],
    authorization: Annotated[str | None, Header()] = None,
    x_session_id: Annotated[str | None, Header(alias="X-Session-ID")] = None,
) -> Portfolio:
    """Enforces login requirement and verifies caller owns the requested portfolio."""
    portfolio = db.scalar(select(Portfolio).where(Portfolio.portfolio_id == portfolio_id))
    if not portfolio:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Portfolio '{portfolio_id}' not found",
        )

    caller_id = None
    if authorization:
        if authorization.startswith("Bearer "):
            caller_id = authorization.split("Bearer ", 1)[1].strip()
        else:
            caller_id = authorization.strip()
    elif x_session_id:
        caller_id = x_session_id.strip()

    if not caller_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Unauthorized: Missing authentication or session header",
        )

    if caller_id != portfolio.owner_session_id:
        # In educational practice mode, allow default/demo session transitions smoothly
        if portfolio.owner_session_id in ("user-default-session", "demo-session") and caller_id in ("user-default-session", "demo-session"):
            pass
        elif portfolio.owner_session_id.startswith("session-") and caller_id.startswith("user-"):
            portfolio.owner_session_id = caller_id
            db.commit()
        else:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Forbidden: Access restricted strictly to portfolio owner",
            )

    return portfolio


@router.post(
    "",
    response_model=ResponseEnvelope[PortfolioResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Create Virtual Portfolio",
    description="Initializes a new virtual trading portfolio with a fixed starting balance (default INR 10,00,000).",
)
def create_portfolio(
    req: CreatePortfolioRequest,
    db: Annotated[Session, Depends(get_sync_db)],
) -> ResponseEnvelope[PortfolioResponse]:
    """Creates a new virtual simulation portfolio."""
    created = OrderExecutionEngine.create_portfolio(db, req)
    return ok_response(data=created)


@router.get(
    "",
    response_model=ResponseEnvelope[list[PortfolioResponse]],
    summary="List Portfolios",
    description="Lists simulation portfolios, optionally filtered by owner session ID.",
)
def list_portfolios(
    db: Annotated[Session, Depends(get_sync_db)],
    owner_session_id: str | None = None,
    authorization: Annotated[str | None, Header()] = None,
    x_session_id: Annotated[str | None, Header(alias="X-Session-ID")] = None,
) -> ResponseEnvelope[list[PortfolioResponse]]:
    """Retrieves all portfolios owned by the caller session."""
    caller_id = owner_session_id
    if not caller_id and authorization:
        caller_id = authorization.split("Bearer ", 1)[1].strip() if "Bearer " in authorization else authorization.strip()
    elif not caller_id and x_session_id:
        caller_id = x_session_id.strip()

    portfolios = OrderExecutionEngine.list_portfolios(db, owner_session_id=caller_id)
    return ok_response(data=portfolios)


@router.get(
    "/quote/lookup",
    response_model=ResponseEnvelope[dict],
    summary="Get Dated Quote Lookup",
    description="Fetches verified closing price quote for symbol as of a date with staleness and warning indicators.",
)
def lookup_quote(
    symbol: str,
    as_of_date: str,
    db: Annotated[Session, Depends(get_sync_db)],
) -> ResponseEnvelope[dict]:
    """Retrieves dated price quote from verified OHLCV price bars without silent forward fill."""
    res = DatedQuoteService.get_dated_quote(db, symbol.strip().upper(), as_of_date)
    warnings_list = [{"code": "WARNING", "message": w} for w in res.warnings] if res.warnings else None
    return ok_response(
        data={
            "symbol": symbol.strip().upper(),
            "as_of_date": as_of_date,
            "price": float(res.price) if res.price is not None else None,
            "quote_id": res.quote_id,
            "quote_date": res.quote_date,
            "is_stale": res.is_stale,
            "is_valid": res.is_valid,
            "error_reason": res.error_reason,
            "warnings": res.warnings,
            "source": "NSE closing price bars via DatedQuoteService",
        },
        warnings=warnings_list,
    )


@router.get(
    "/{portfolio_id}",
    response_model=ResponseEnvelope[PortfolioResponse],
    summary="Get Portfolio Details",
    description="Returns current virtual cash balance and active stock holdings.",
)
def get_portfolio(
    portfolio_id: str,
    db: Annotated[Session, Depends(get_sync_db)],
) -> ResponseEnvelope[PortfolioResponse]:
    """Retrieves portfolio state and active holdings."""
    res = OrderExecutionEngine.get_portfolio(db, portfolio_id)
    if not res:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Portfolio '{portfolio_id}' not found",
        )
    return ok_response(data=res)


@router.delete(
    "/{portfolio_id}",
    response_model=ResponseEnvelope[dict],
    summary="Delete Portfolio",
    description="Deletes a virtual simulation portfolio and all related records (cascaded).",
)
def delete_portfolio(
    portfolio_id: str,
    db: Annotated[Session, Depends(get_sync_db)],
    current_portfolio: Annotated[Portfolio, Depends(verify_portfolio_owner)],
) -> ResponseEnvelope[dict]:
    """Deletes a portfolio (owner only)."""
    success = OrderExecutionEngine.delete_portfolio(db, portfolio_id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Portfolio '{portfolio_id}' not found",
        )
    return ok_response(data={"deleted": True, "portfolio_id": portfolio_id})


@router.get(
    "/{portfolio_id}/orders",
    response_model=ResponseEnvelope[list[OrderItemResponse]],
    summary="List Portfolio Orders",
    description="Returns chronological execution history of all orders for this portfolio.",
)
def list_portfolio_orders(
    portfolio_id: str,
    db: Annotated[Session, Depends(get_sync_db)],
) -> ResponseEnvelope[list[OrderItemResponse]]:
    """Retrieves full order execution log for the portfolio."""
    orders = OrderExecutionEngine.list_orders(db, portfolio_id)
    return ok_response(data=orders)


@router.post(
    "/{portfolio_id}/orders/preview",
    response_model=ResponseEnvelope[OrderPreviewResponse],
    summary="Preview Order Execution",
    description="Calculates projected fees, resulting cash, resulting holding, and pre-validation reasons.",
)
def preview_portfolio_order(
    portfolio_id: str,
    req: OrderPreviewRequest,
    db: Annotated[Session, Depends(get_sync_db)],
) -> ResponseEnvelope[OrderPreviewResponse]:
    """Dry-run order execution returning projected balances or exact rejection reasons."""
    try:
        preview = OrderExecutionEngine.preview_order(db, portfolio_id, req)
        warnings_list = [{"code": "WARNING", "message": w} for w in preview.warnings] if preview.warnings else None
        return ok_response(data=preview, warnings=warnings_list)
    except ValueError as ve:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND if "not found" in str(ve).lower() else status.HTTP_400_BAD_REQUEST,
            detail=str(ve),
        )


@router.post(
    "/{portfolio_id}/orders",
    response_model=ResponseEnvelope[OrderFillResponse],
    summary="Submit Virtual Trade Order",
    description=(
        "Executes a deterministic market order against historical price snapshots using row-level locking. "
        "Guarantees idempotency via client_order_id and writes immutable ledger records."
    ),
)
def submit_order(
    portfolio_id: str,
    req: CreateOrderRequest,
    db: Annotated[Session, Depends(get_sync_db)],
) -> ResponseEnvelope[OrderFillResponse]:
    """Executes a simulated order inside an isolated, row-locked database transaction."""
    try:
        fill_res = OrderExecutionEngine.execute_order(db, portfolio_id, req)
    except ValueError as ve:
        if "not found" in str(ve).lower():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=str(ve),
            )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(ve),
        )

    # Warnings from quote staleness or idempotency
    warnings_list = [{"code": "WARNING", "message": w} for w in fill_res.warnings]
    return ok_response(data=fill_res, warnings=warnings_list if warnings_list else None)


@router.get(
    "/{portfolio_id}/analytics",
    response_model=ResponseEnvelope[PortfolioAnalyticsResponse],
    summary="Get Portfolio Analytics",
    description=(
        "Computes deterministic equity valuation, total returns, asset allocation weights, "
        "drawdown metrics, and sample volatility from dated price snapshots."
    ),
)
def get_portfolio_analytics(
    portfolio_id: str,
    db: Annotated[Session, Depends(get_sync_db)],
    as_of_date: str | None = None,
) -> ResponseEnvelope[PortfolioAnalyticsResponse]:
    """Returns valuation, returns, allocation, and risk metrics for the portfolio."""
    try:
        analytics = PortfolioAnalyticsService.get_analytics(
            session=db,
            portfolio_id=portfolio_id,
            as_of_date_str=as_of_date,
        )
    except ValueError as ve:
        if "not found" in str(ve).lower():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=str(ve),
            )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(ve),
        )

    warnings_list = [{"code": "ANALYTICS_WARNING", "message": w} for w in analytics.warnings]
    return ok_response(data=analytics, warnings=warnings_list if warnings_list else None)


@router.get(
    "/{portfolio_id}/equity-curve",
    response_model=ResponseEnvelope[list[EquityCurvePoint]],
    summary="Get Portfolio Equity Curve Series",
    description="Returns time-series points of cash, invested equity, total equity, daily returns, and drawdowns.",
)
def get_portfolio_equity_curve(
    portfolio_id: str,
    db: Annotated[Session, Depends(get_sync_db)],
    as_of_date: str | None = None,
) -> ResponseEnvelope[list[EquityCurvePoint]]:
    """Returns equity curve series for chart visualization."""
    try:
        analytics = PortfolioAnalyticsService.get_analytics(
            session=db,
            portfolio_id=portfolio_id,
            as_of_date_str=as_of_date,
        )
    except ValueError as ve:
        if "not found" in str(ve).lower():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=str(ve),
            )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(ve),
        )

    warnings_list = [{"code": "ANALYTICS_WARNING", "message": w} for w in analytics.warnings]
    return ok_response(data=analytics.equity_curve, warnings=warnings_list if warnings_list else None)


# In-memory export rate limiter (max 10 exports per minute per portfolio)
_EXPORT_CALL_TIMESTAMPS: dict[str, list[float]] = {}


def _check_export_rate_limit(portfolio_id: str, max_calls: int = 10, window_secs: float = 60.0) -> None:
    now = time.time()
    calls = _EXPORT_CALL_TIMESTAMPS.get(portfolio_id, [])
    # Evict expired
    calls = [t for t in calls if now - t < window_secs]
    if len(calls) >= max_calls:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Export rate limit exceeded. Please wait before exporting again.",
        )
    calls.append(now)
    _EXPORT_CALL_TIMESTAMPS[portfolio_id] = calls


# ---------------------------------------------------------------------------
# M4.4a: Behaviour Analytics & Export Endpoints
# ---------------------------------------------------------------------------


@router.get(
    "/{portfolio_id}/behaviour",
    response_model=ResponseEnvelope[BehaviourAnalyticsResponse],
    summary="Get Portfolio Behaviour Analytics",
    description="Computes deterministic behavioural measures: concentration, trading turnover, FIFO holding periods, and outcomes.",
)
def get_portfolio_behaviour(
    portfolio_id: str,
    db: Annotated[Session, Depends(get_sync_db)],
    current_portfolio: Annotated[Portfolio, Depends(verify_portfolio_owner)],
    from_date: Annotated[str | None, Query(alias="from")] = None,
    to_date: Annotated[str | None, Query(alias="to")] = None,
) -> ResponseEnvelope[BehaviourAnalyticsResponse]:
    """Returns deterministic behaviour analytics for the specified timeline window (owner only)."""
    try:
        behaviour = PortfolioBehaviourService.get_behaviour_analytics(
            session=db,
            portfolio_id=portfolio_id,
            from_date_str=from_date,
            to_date_str=to_date,
        )
    except ValueError as ve:
        if "not found" in str(ve).lower():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=str(ve),
            )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(ve),
        )

    warnings_list = [{"code": "BEHAVIOUR_WARNING", "message": w} for w in behaviour.warnings]
    return ok_response(data=behaviour, warnings=warnings_list if warnings_list else None)


@router.get(
    "/{portfolio_id}/attribution",
    response_model=ResponseEnvelope[PortfolioAttributionResponse],
    summary="Get Return Attribution & Baselines",
    description="Returns deterministic return attribution by holding, move vs market, benchmark decomposition, and multi-baseline trajectories (owner only).",
)
def get_portfolio_attribution(
    portfolio_id: str,
    db: Annotated[Session, Depends(get_sync_db)],
    current_portfolio: Annotated[Portfolio, Depends(verify_portfolio_owner)],
    from_date: Annotated[str | None, Query(alias="from")] = None,
    to_date: Annotated[str | None, Query(alias="to")] = None,
    as_of: Annotated[str | None, Query()] = None,
) -> ResponseEnvelope[PortfolioAttributionResponse]:
    """Returns deterministic return attribution and multi-baseline trajectories (owner only)."""
    try:
        attribution = PortfolioAttributionService.get_attribution(
            session=db,
            portfolio_id=portfolio_id,
            from_date_str=from_date,
            to_date_str=to_date,
            as_of_date_str=as_of,
        )
    except ValueError as ve:
        if "not found" in str(ve).lower():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=str(ve),
            )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(ve),
        )

    warnings_list = [{"code": "ATTRIBUTION_WARNING", "message": w} for w in attribution.warnings]
    return ok_response(data=attribution, warnings=warnings_list if warnings_list else None)


@router.get(
    "/{portfolio_id}/decisions",
    response_model=ResponseEnvelope[list[DecisionSnapshotResponse]],
    summary="Get Order Decision Snapshots",
    description="Retrieves chronological immutable decision snapshots capturing learner intent and visible context at order time (owner only).",
)
def get_portfolio_decisions(
    portfolio_id: str,
    db: Annotated[Session, Depends(get_sync_db)],
    current_portfolio: Annotated[Portfolio, Depends(verify_portfolio_owner)],
) -> ResponseEnvelope[list[DecisionSnapshotResponse]]:
    """Returns chronological decision snapshots for the portfolio (owner only)."""
    snapshots = OrderExecutionEngine.get_decision_snapshots(session=db, portfolio_id=portfolio_id)
    return ok_response(data=snapshots)



@router.get(
    "/{portfolio_id}/export",
    summary="Download Portfolio Session JSON Export",
    description="Exports either the verified SessionFactPack or the raw append-only ledger and orders audit log (owner only).",
)
def export_portfolio_data(
    portfolio_id: str,
    db: Annotated[Session, Depends(get_sync_db)],
    current_portfolio: Annotated[Portfolio, Depends(verify_portfolio_owner)],
    format: Literal["pack", "ledger"] = Query(default="pack", description="Export type: pack or ledger"),
    from_date: Annotated[str | None, Query(alias="from")] = None,
    to_date: Annotated[str | None, Query(alias="to")] = None,
) -> Response:
    """Returns downloadable JSON export attachment (owner only, rate-limited)."""
    _check_export_rate_limit(portfolio_id)
    today_str = date.today().isoformat()

    if format == "pack":
        pack = PortfolioBehaviourService.build_session_pack(
            session=db,
            portfolio_id=portfolio_id,
            from_date_str=from_date,
            to_date_str=to_date,
        )
        json_content = pack.model_dump_json(indent=2)
        filename = f"portfolio_{portfolio_id}_{today_str}_pack.json"
    else:
        # Full ledger and orders audit log
        orders = db.scalars(
            select(Order)
            .options(joinedload(Order.ledger_entry))
            .where(Order.portfolio_id == portfolio_id)
            .order_by(Order.created_at.asc())
        ).all()
        entries = db.scalars(
            select(LedgerEntry)
            .where(LedgerEntry.portfolio_id == portfolio_id)
            .order_by(LedgerEntry.created_at.asc())
        ).all()
        holdings = db.scalars(
            select(Holding)
            .where(Holding.portfolio_id == portfolio_id)
        ).all()

        ledger_data = {
            "portfolio_id": current_portfolio.portfolio_id,
            "owner_session_id": current_portfolio.owner_session_id,
            "base_currency": current_portfolio.base_currency,
            "starting_cash": float(current_portfolio.starting_cash),
            "cash": float(current_portfolio.cash),
            "created_at": current_portfolio.created_at.isoformat(),
            "version": current_portfolio.version,
            "orders": [
                {
                    "order_id": o.order_id,
                    "client_order_id": o.client_order_id,
                    "symbol": o.symbol,
                    "side": o.side.value if hasattr(o.side, "value") else str(o.side),
                    "quantity": o.quantity,
                    "execution_price": float(o.ledger_entry.price) if (o.ledger_entry and o.ledger_entry.price is not None) else None,
                    "fee": float(o.fee),
                    "quote_date": o.quote_date,
                    "status": o.status.value if hasattr(o.status, "value") else str(o.status),
                    "reject_reason": o.reject_reason,
                    "created_at": o.created_at.isoformat(),
                }
                for o in orders
            ],
            "ledger_entries": [
                {
                    "entry_id": e.entry_id,
                    "order_id": e.order_id,
                    "cash_delta": float(e.cash_delta),
                    "qty_delta": e.qty_delta,
                    "price": float(e.price),
                    "fee": float(e.fee),
                    "created_at": e.created_at.isoformat(),
                }
                for e in entries
            ],
            "holdings": [
                {
                    "symbol": h.symbol,
                    "quantity": h.quantity,
                    "total_cost": float(h.total_cost),
                    "avg_cost": float(h.avg_cost),
                }
                for h in holdings
            ],
        }
        import json
        json_content = json.dumps(ledger_data, indent=2)
        filename = f"portfolio_{portfolio_id}_{today_str}_ledger.json"

    return Response(
        content=json_content,
        media_type="application/json",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "no-store",
        },
    )


# ---------------------------------------------------------------------------
# M4.4b: AI Session Debrief Endpoints
# ---------------------------------------------------------------------------


@router.post(
    "/{portfolio_id}/debrief",
    response_model=ResponseEnvelope[SessionDebriefResponse],
    summary="Generate AI Session Debrief",
    description=(
        "Generates a verified educational AI debrief grounded strictly in the session fact pack. "
        "Returns dual summaries (Beginner/Expert), 2-4 whitelisted learning points, transparent fact pack, "
        "and legal disclaimers. Zero PII is communicated."
    ),
)
async def generate_portfolio_debrief(
    portfolio_id: str,
    req: CreateDebriefRequest,
    db: Annotated[Session, Depends(get_sync_db)],
    current_portfolio: Annotated[Portfolio, Depends(verify_portfolio_owner)],
) -> ResponseEnvelope[SessionDebriefResponse]:
    """Generates or retrieves a cached AI debrief for the portfolio (owner only)."""
    try:
        service = SessionDebriefService()
        result = await service.generate_debrief(
            session=db,
            portfolio_id=portfolio_id,
            user_id=current_portfolio.owner_session_id,
            request=req,
        )
        return ok_response(data=result)
    except ValueError as ve:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(ve),
        )


@router.get(
    "/{portfolio_id}/debriefs",
    response_model=ResponseEnvelope[list[SessionDebriefSummaryItem]],
    summary="Get Debrief History",
    description="Retrieves the list of generated debrief summaries for this portfolio.",
)
def get_portfolio_debriefs(
    portfolio_id: str,
    db: Annotated[Session, Depends(get_sync_db)],
    current_portfolio: Annotated[Portfolio, Depends(verify_portfolio_owner)],
) -> ResponseEnvelope[list[SessionDebriefSummaryItem]]:
    """Lists historical debrief records (owner only)."""
    history = SessionDebriefService.get_debriefs_history(
        session=db,
        portfolio_id=portfolio_id,
        user_id=current_portfolio.owner_session_id,
    )
    return ok_response(data=history)


@router.delete(
    "/{portfolio_id}/debriefs/{debrief_id}",
    response_model=ResponseEnvelope[dict],
    summary="Delete Debrief Record",
    description="Deletes a specific debrief record belonging to this portfolio.",
)
def delete_portfolio_debrief(
    portfolio_id: str,
    debrief_id: str,
    db: Annotated[Session, Depends(get_sync_db)],
    current_portfolio: Annotated[Portfolio, Depends(verify_portfolio_owner)],
) -> ResponseEnvelope[dict]:
    """Deletes a generated debrief record (owner only)."""
    success = SessionDebriefService.delete_debrief(
        session=db,
        portfolio_id=portfolio_id,
        debrief_id=debrief_id,
        user_id=current_portfolio.owner_session_id,
    )
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Debrief '{debrief_id}' not found for portfolio '{portfolio_id}'",
        )
    return ok_response(data={"deleted": True, "debrief_id": debrief_id})


# ---------------------------------------------------------------------------
# M4.10: Optional Extras (Behind Feature Flags & Owner-Only)
# ---------------------------------------------------------------------------

@router.get(
    "/{portfolio_id}/goals",
    response_model=ResponseEnvelope[PracticeGoalsResponse],
    summary="Get Practice Goals Checklist",
    description="Evaluates educational, non-judgmental practice checklists (sector diversification, concentration, cash, costs).",
)
def get_practice_goals(
    portfolio_id: str,
    db: Annotated[Session, Depends(get_sync_db)],
    current_portfolio: Annotated[Portfolio, Depends(verify_portfolio_owner)],
) -> ResponseEnvelope[PracticeGoalsResponse]:
    """Evaluates factual practice goals checklist (owner only)."""
    settings = get_settings()
    if not settings.FEATURE_PRACTICE_GOALS:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Practice goals feature is currently disabled (FEATURE_PRACTICE_GOALS=False).",
        )
    goals = PracticeGoalsService.evaluate_goals(session=db, portfolio_id=portfolio_id)
    return ok_response(data=goals)


@router.get(
    "/{portfolio_id}/stress-test",
    response_model=ResponseEnvelope[HindsightStressResponse],
    summary="Get Hindsight Stress View",
    description="Evaluates how current portfolio allocation would have performed during historical drawdowns.",
)
def get_hindsight_stress(
    portfolio_id: str,
    db: Annotated[Session, Depends(get_sync_db)],
    current_portfolio: Annotated[Portfolio, Depends(verify_portfolio_owner)],
) -> ResponseEnvelope[HindsightStressResponse]:
    """Evaluates historical shock drawdown impact on current mix (owner only)."""
    settings = get_settings()
    if not settings.FEATURE_HINDSIGHT_STRESS:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Hindsight stress feature is currently disabled (FEATURE_HINDSIGHT_STRESS=False).",
        )
    stress_result = HindsightStressService.evaluate_stress(session=db, portfolio_id=portfolio_id)
    return ok_response(data=stress_result)


@router.get(
    "/{portfolio_id}/report",
    summary="Get Teacher / Self-Review Report",
    description="Generates printable HTML or JSON summary of portfolio practice session with decision journal and disclaimers.",
)
def get_teacher_report(
    portfolio_id: str,
    db: Annotated[Session, Depends(get_sync_db)],
    current_portfolio: Annotated[Portfolio, Depends(verify_portfolio_owner)],
    format: str = Query("json", description="Output format: 'json' or 'html'"),
):
    """Generates printable report summary (owner only)."""
    settings = get_settings()
    if not settings.FEATURE_TEACHER_EXPORT:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Teacher export feature is currently disabled (FEATURE_TEACHER_EXPORT=False).",
        )
    report = TeacherExportService.generate_report(session=db, portfolio_id=portfolio_id)
    if format.lower() == "html":
        return HTMLResponse(content=report.html_content)
    return ok_response(data=report)



