"""Facts and Validation Explainability API Endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.envelope import ResponseEnvelope, ok_response
from app.core.errors import NotFoundError
from app.db.session import get_db_session
from app.repositories.validation_repository import ValidationRepository
from app.schemas.validation import FactValidationResponse, ValidationResultItem
from app.api.deps_auth import require_admin

router = APIRouter(prefix="/facts", tags=["Facts"])


@router.get(
    "/{fact_id}/validation",
    response_model=ResponseEnvelope[FactValidationResponse],
    status_code=status.HTTP_200_OK,
    summary="Get validation results and explainability logs for a fact", dependencies=[Depends(require_admin)],
)
async def get_fact_validation(
    fact_id: str,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> ResponseEnvelope[FactValidationResponse]:
    """Retrieves all 6 deterministic check results and evidence links for a fact."""
    repo = ValidationRepository(session)
    fact = await repo.get_fact_by_id(fact_id)
    if not fact:
        raise NotFoundError("Fact", fact_id)

    results = [
        ValidationResultItem(
            result_id=vr.result_id,
            check_name=vr.check_name,
            passed=vr.passed,
            detail_json=vr.detail_json,
            run_at=vr.run_at,
        )
        for vr in (fact.validation_results or [])
    ]

    response = FactValidationResponse(
        fact_id=fact.fact_id,
        status=fact.status,
        fact_key=fact.fact_key,
        relation_type=fact.relation_type,
        subject_entity_id=fact.subject_entity_id,
        object_entity_id=fact.object_entity_id,
        value_numeric=str(fact.value_numeric) if fact.value_numeric is not None else None,
        unit=fact.unit,
        period=fact.period,
        basis=fact.basis,
        evidence_count=len(fact.evidence_items or []),
        validation_results=results,
    )
    return ok_response(response)
