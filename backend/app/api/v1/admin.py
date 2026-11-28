"""Administrative API Endpoints for Ingestion, Pipeline Monitoring, and Coverage Management."""

from typing import Annotated, Any

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps_auth import CurrentAdmin, require_admin
from app.core.config import get_settings
from app.core.envelope import ResponseEnvelope, ok_response
from app.core.errors import AppError, ValidationError
from app.services.m3_learning import glossary_editing
from pydantic import BaseModel, Field
from app.db.session import get_db_session, get_sync_db
from app.models.glossary import GlossaryCategory, GlossaryDifficulty, GlossaryStatus, GlossaryTerm
from app.schemas.companies import AdminCoverageResponse, IngestionRequestResponse
from app.schemas.chat import (
    ChatFeedbackItem,
    ChatUsageResponse,
    UnknownTermItem,
)
from app.schemas.glossary import GlossaryTermResponse
from app.services.m1_facts.facts_service import FactsService
from app.services.m1_ingestion.pipeline_service import IngestionPipelineService
from app.services.m3_learning.chatbot_service import ChatbotService
from app.services.m3_learning.glossary_service import GlossaryService
from sqlalchemy import select, or_
from sqlalchemy.orm import Session
from datetime import datetime, timezone

# Every admin route requires an ADMIN account (role in the signed access token)
router = APIRouter(prefix="/admin", tags=["Admin Ingestion & Coverage"], dependencies=[Depends(require_admin)])


@router.get(
    "/coverage",
    response_model=ResponseEnvelope[AdminCoverageResponse],
    status_code=status.HTTP_200_OK,
    summary="Get administrative coverage matrix and pending ingestion requests",
)
async def get_admin_coverage(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> ResponseEnvelope[AdminCoverageResponse]:
    """Returns company-by-company pipeline stage breakdown and ingestion request queue."""
    service = FactsService(session)
    data = await service.get_admin_coverage()
    return ok_response(data=data)


@router.get(
    "/ingestion-requests",
    response_model=ResponseEnvelope[list[IngestionRequestResponse]],
    status_code=status.HTTP_200_OK,
    summary="List all user-submitted ingestion requests",
)
async def list_ingestion_requests(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> ResponseEnvelope[list[IngestionRequestResponse]]:
    """Lists pending and historical ingestion requests for registry companies."""
    service = FactsService(session)
    data = await service.get_admin_coverage()
    return ok_response(data=data.ingestion_requests)


@router.get(
    "/network-status",
    status_code=status.HTTP_200_OK,
    summary="Checks whether direct external URL fetching is enabled",
)
async def get_network_status() -> ResponseEnvelope[dict[str, Any]]:
    """Reports whether backend URL downloads are permitted in the current network environment."""
    return ok_response(
        data={
            "url_fetch_enabled": False,
            "reason": "Direct URL downloads disabled in offline environment. Please use file upload.",
        }
    )


@router.post(
    "/ingest",
    status_code=status.HTTP_200_OK,
    summary="Upload and ingest a regulatory filing PDF with per-stage progress",
)
async def admin_ingest_filing(
    company_id: Annotated[str, Form(...)],
    filing_type: Annotated[str, Form(...)],
    file: Annotated[UploadFile, File(...)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    title: Annotated[str | None, Form()] = None,
    version_label: Annotated[str, Form()] = "v1",
    supersedes_version_id: Annotated[str | None, Form()] = None,
) -> ResponseEnvelope[dict[str, Any]]:
    """Runs the complete M1 pipeline on uploaded PDF bytes with per-stage status tracking."""
    content = await file.read()
    if not content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty (0 bytes).",
        )

    pipeline = IngestionPipelineService(session)
    result = await pipeline.ingest_filing_bytes(
        content=content,
        company_id=company_id,
        filing_type=filing_type,
        title=title or file.filename or "Regulatory Filing",
        version_label=version_label,
        supersedes_version_id=supersedes_version_id,
        resume=True,
    )
    return ok_response(data=result)


# --- Module 3.7 Admin Glossary Review Endpoints ---


@router.get(
    "/glossary/terms",
    response_model=ResponseEnvelope[list[GlossaryTermResponse]],
    status_code=status.HTTP_200_OK,
    summary="List all glossary terms for administrative review and audit",
)
def list_admin_glossary_terms(
    status_filter: Annotated[GlossaryStatus | None, None] = None,
    category: Annotated[GlossaryCategory | None, None] = None,
    search: Annotated[str | None, None] = None,
    limit: int = 150,
    db: Annotated[Session, Depends(get_sync_db)] = None,
) -> ResponseEnvelope[list[GlossaryTermResponse]]:
    """Lists terms across DRAFT and APPROVED statuses with complete audit logs."""
    stmt = select(GlossaryTerm)
    if status_filter:
        stmt = stmt.where(GlossaryTerm.status == status_filter)
    if category:
        stmt = stmt.where(GlossaryTerm.category == category)
    if search and search.strip():
        q = f"%{search.strip().lower()}%"
        stmt = stmt.where(
            or_(
                GlossaryTerm.term_id.ilike(q),
                GlossaryTerm.canonical_term.ilike(q),
                GlossaryTerm.definition_text.ilike(q),
            )
        )
    stmt = stmt.order_by(GlossaryTerm.canonical_term.asc()).limit(limit)
    terms = db.scalars(stmt).all()
    results = [GlossaryService._to_response(t) for t in terms]
    return ok_response(data=results)


class GlossaryTermUpdate(BaseModel):
    """Fields an admin can edit. Omitted fields stay as they are."""

    canonical_term: str | None = Field(None, max_length=128)
    definition_text: str | None = None
    plain_meaning: str | None = None
    why_it_matters: str | None = None
    how_to_read: str | None = None
    simple_analogy: str | None = None
    limitations: str | None = None
    history_note: str | None = None
    aliases: list[str] | None = None
    common_misconceptions: list[str] | None = None
    category: str | None = None
    difficulty: str | None = None


@router.patch(
    "/glossary/terms/{term_id}",
    response_model=ResponseEnvelope[GlossaryTermResponse],
    summary="Edit a glossary term (name, text fields, category, level)",
)
def update_glossary_term(
    term_id: str,
    body: GlossaryTermUpdate,
    admin: CurrentAdmin,
    db: Annotated[Session, Depends(get_sync_db)] = None,
) -> ResponseEnvelope[GlossaryTermResponse]:
    term = glossary_editing.update_term(db, term_id, body.model_dump(exclude_unset=True), admin.user_id)
    return ok_response(data=GlossaryService._to_response(term))


@router.post(
    "/glossary/terms/{term_id}/approve",
    response_model=ResponseEnvelope[GlossaryTermResponse],
    status_code=status.HTTP_200_OK,
    summary="Approve a draft glossary term with reviewer audit trail",
)
def approve_glossary_term(
    term_id: str,
    admin: CurrentAdmin,
    note: str | None = None,
    db: Annotated[Session, Depends(get_sync_db)] = None,
) -> ResponseEnvelope[GlossaryTermResponse]:
    """Marks a term as APPROVED and records an audit log entry."""
    reviewer_id = admin.user_id
    stmt = select(GlossaryTerm).where(GlossaryTerm.term_id == term_id)
    term = db.scalar(stmt)
    if not term:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Glossary term '{term_id}' not found.",
        )

    # Never publish the automatic draft's placeholder text to learners
    problems = glossary_editing.placeholder_problems(term)
    if problems:
        raise ValidationError(
            "Finish these fields before approving: " + ", ".join(problems) + ".",
            code="TERM_INCOMPLETE",
            details={"fields": problems},
        )

    now_iso = datetime.now(timezone.utc).isoformat()
    term.status = GlossaryStatus.APPROVED
    term.reviewed_by = reviewer_id
    term.updated_at = datetime.now(timezone.utc)

    audit_entry = {
        "action": "APPROVED",
        "reviewed_by": reviewer_id,
        "timestamp": now_iso,
        "note": note or "Approved by admin curator",
    }
    current_audit = list(term.audit_log or [])
    current_audit.append(audit_entry)
    term.audit_log = current_audit

    db.commit()
    db.refresh(term)
    return ok_response(data=GlossaryService._to_response(term))


@router.post(
    "/glossary/terms/{term_id}/reject",
    response_model=ResponseEnvelope[GlossaryTermResponse],
    status_code=status.HTTP_200_OK,
    summary="Reject or set a glossary term back to DRAFT",
)
def reject_glossary_term(
    term_id: str,
    admin: CurrentAdmin,
    note: str | None = None,
    db: Annotated[Session, Depends(get_sync_db)] = None,
) -> ResponseEnvelope[GlossaryTermResponse]:
    """Sets term status to DRAFT and records an audit log entry."""
    reviewer_id = admin.user_id
    stmt = select(GlossaryTerm).where(GlossaryTerm.term_id == term_id)
    term = db.scalar(stmt)
    if not term:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Glossary term '{term_id}' not found.",
        )

    now_iso = datetime.now(timezone.utc).isoformat()
    term.status = GlossaryStatus.DRAFT
    term.reviewed_by = None
    term.updated_at = datetime.now(timezone.utc)

    audit_entry = {
        "action": "REJECTED",
        "reviewed_by": reviewer_id,
        "timestamp": now_iso,
        "note": note or "Rejected / revision requested by admin curator",
    }
    current_audit = list(term.audit_log or [])
    current_audit.append(audit_entry)
    term.audit_log = current_audit

    db.commit()
    db.refresh(term)
    return ok_response(data=GlossaryService._to_response(term))


@router.get(
    "/glossary/unknown-terms",
    response_model=ResponseEnvelope[list[UnknownTermItem]],
    status_code=status.HTTP_200_OK,
    summary="List unknown terms captured from user queries for triage",
)
def list_unknown_terms(
    status_filter: Annotated[str | None, Query(alias="status", description="Filter by status")] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    db: Annotated[Session, Depends(get_sync_db)] = None,
) -> ResponseEnvelope[list[UnknownTermItem]]:
    """Returns unknown terms logged during chat sessions for curation."""
    items = ChatbotService.list_unknown_terms(session=db, status_filter=status_filter, limit=limit)
    return ok_response(data=items)


@router.post(
    "/glossary/unknown-terms/{unknown_term_id}/draft",
    response_model=ResponseEnvelope[GlossaryTermResponse],
    status_code=status.HTTP_200_OK,
    summary="Draft an unknown term into the glossary as DRAFT status",
)
def draft_unknown_term(
    unknown_term_id: str,
    admin: CurrentAdmin,
    note: str | None = None,
    db: Annotated[Session, Depends(get_sync_db)] = None,
) -> ResponseEnvelope[GlossaryTermResponse]:
    """Converts an unknown term query into a draft glossary entry flagged for editorial review."""
    reviewer_id = admin.user_id
    drafted = ChatbotService.draft_unknown_term(
        session=db,
        unknown_term_id=unknown_term_id,
        reviewer_id=reviewer_id,
        note=note,
    )
    if not drafted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Unknown term '{unknown_term_id}' not found",
        )
    return ok_response(data=GlossaryService._to_response(drafted))


@router.get(
    "/terms/feedback",
    response_model=ResponseEnvelope[list[ChatFeedbackItem]],
    status_code=status.HTTP_200_OK,
    summary="List feedback ratings submitted on chatbot responses",
)
def list_chatbot_feedback(
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    db: Annotated[Session, Depends(get_sync_db)] = None,
) -> ResponseEnvelope[list[ChatFeedbackItem]]:
    """Returns feedback entries for chatbot responses."""
    items = ChatbotService.list_feedback(session=db, limit=limit)
    return ok_response(data=items)


@router.get(
    "/terms/usage",
    response_model=ResponseEnvelope[ChatUsageResponse],
    status_code=status.HTTP_200_OK,
    summary="Get aggregated usage, cache hit rate and configured capacity caps",
)
def get_chatbot_usage(
    db: Annotated[Session, Depends(get_sync_db)] = None,
) -> ResponseEnvelope[ChatUsageResponse]:
    """Returns aggregated usage telemetry and system caps."""
    stats = ChatbotService.get_usage_and_caps(session=db)
    return ok_response(data=stats)






# --------------------------------------------------------------------------- market data sources
@router.get(
    "/market/runs",
    response_model=ResponseEnvelope[dict],
    status_code=status.HTTP_200_OK,
    summary="Recent price-provider runs and current data-source status",
)
def list_market_provider_runs(
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    db: Annotated[Session, Depends(get_sync_db)] = None,
) -> ResponseEnvelope[dict]:
    """Returns recent provider_run rows plus the market data status used by the status bar."""
    from app.services.market.market_status import build_market_status, recent_runs
    from app.services.market.price_refresh import _run_lock, get_default_service

    svc = get_default_service()
    return ok_response(
        data={
            "status": build_market_status(
                db,
                primary=svc.primary,
                fallback=svc.fallback,
                scheduler_enabled=get_settings().PRICE_REFRESH_ENABLED,
            ),
            "runs": recent_runs(db, limit=limit),
            "refresh_running": _run_lock.locked(),
        }
    )


@router.post(
    "/market/refresh",
    response_model=ResponseEnvelope[dict],
    status_code=status.HTTP_202_ACCEPTED,
    summary="Start a price refresh for missing trading days (runs in the background)",
)
def start_market_refresh(
    background_tasks: BackgroundTasks,
    payload: dict[str, Any] | None = None,
) -> ResponseEnvelope[dict]:
    """Starts an idempotent refresh; optional {"symbols": [...]} limits it to those symbols."""
    from app.services.market.price_refresh import _run_lock, get_default_service

    if _run_lock.locked():
        return ok_response(data={"status": "already_running"})
    symbols = None
    if payload and isinstance(payload.get("symbols"), list):
        symbols = [str(s).strip().upper() for s in payload["symbols"] if str(s).strip()][:100] or None
    background_tasks.add_task(get_default_service().run, symbols)
    return ok_response(data={"status": "started", "symbols": symbols})
