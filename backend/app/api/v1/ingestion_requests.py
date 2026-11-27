"""Public Ingestion Request Endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.envelope import ResponseEnvelope, ok_response
from app.db.session import get_db_session
from app.schemas.companies import IngestionRequestCreate, IngestionRequestResponse
from app.services.m1_facts.facts_service import FactsService
from app.api.deps_auth import CurrentUser

router = APIRouter(prefix="/ingestion-requests", tags=["Ingestion Requests"])


@router.post(
    "",
    response_model=ResponseEnvelope[IngestionRequestResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Submit a request to ingest regulatory filings for an uningested registry company",
)
async def create_ingestion_request(
    payload: IngestionRequestCreate,
    user: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> ResponseEnvelope[IngestionRequestResponse]:
    """Records an ingestion request in the database without immediately triggering processing."""
    service = FactsService(session)
    result = await service.create_ingestion_request(
        company_id=payload.company_id,
        notes=payload.notes,
        # Who asked comes from the token; the free-text label is not trusted
        requested_by="customer",
        requested_by_user_id=user.user_id,
    )
    return ok_response(data=result)

