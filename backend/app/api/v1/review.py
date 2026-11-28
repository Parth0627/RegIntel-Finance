from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps_auth import CurrentAdmin, require_admin
from app.core.envelope import ResponseEnvelope, ok_response
from app.db.session import get_db_session
from app.models.review import ReviewItemType, ReviewStatus
from app.schemas.review import (
    ReviewDecisionRequest,
    ReviewDecisionResponse,
    ReviewItemDetail,
    ReviewItemListResponse,
)
from app.services.m1_review.review_service import ReviewService

# Every review route changes or reveals unpublished facts, so all of them need the admin token
router = APIRouter(
    prefix="/review", tags=["Review Queue"], dependencies=[Depends(require_admin)]
)


@router.get("/items", response_model=ResponseEnvelope[ReviewItemListResponse])
async def list_review_items(
    status: ReviewStatus | None = Query(None, description="Filter by status"),
    type: ReviewItemType | None = Query(None, alias="type", description="Filter by item type"),
    company_id: str | None = Query(None, description="Filter by company ID"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    session: AsyncSession = Depends(get_db_session),
) -> ResponseEnvelope[ReviewItemListResponse]:
    """Retrieves paginated review queue items with progress counters."""
    service = ReviewService(session)
    result = await service.list_items(
        status=status,
        item_type=type,
        company_id=company_id,
        limit=limit,
        offset=offset,
    )
    return ok_response(data=result)


@router.get("/items/{review_id}", response_model=ResponseEnvelope[ReviewItemDetail])
async def get_review_item(
    review_id: str,
    session: AsyncSession = Depends(get_db_session),
) -> ResponseEnvelope[ReviewItemDetail]:
    """Retrieves full detail of a review item with validation results and evidence."""
    service = ReviewService(session)
    detail = await service.get_item_detail(review_id)
    return ok_response(data=detail)


@router.post("/items/{review_id}/decision", response_model=ResponseEnvelope[ReviewDecisionResponse])
async def submit_review_decision(
    review_id: str,
    payload: ReviewDecisionRequest,
    admin: CurrentAdmin,
    session: AsyncSession = Depends(get_db_session),
) -> ResponseEnvelope[ReviewDecisionResponse]:
    """Applies a human review decision with optimistic locking and audit logging."""
    # The audit trail records the signed-in admin, whatever the request body says
    payload = payload.model_copy(update={"editor": admin.user_id})
    service = ReviewService(session)
    result = await service.submit_decision(review_id, payload)
    return ok_response(data=result)


@router.post("/sync", response_model=ResponseEnvelope[dict[str, int]])
async def sync_review_queue(
    session: AsyncSession = Depends(get_db_session),
) -> ResponseEnvelope[dict[str, int]]:
    """Scans pending validation and entity reviews into queue items."""
    service = ReviewService(session)
    created = await service.sync_queue_from_unvalidated()
    return ok_response(data={"created_items": created})
