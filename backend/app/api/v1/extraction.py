import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps_auth import require_admin
from app.core.envelope import ResponseEnvelope, ok_response
from app.core.errors import NotFoundError
from app.db.session import get_db_session
from app.repositories.extraction_repository import ExtractionRepository
from app.schemas.extraction import (
    CandidateFactItem,
    ExtractionRunResponse,
    RejectedCandidateItem,
)

router = APIRouter(prefix="/extraction-runs", tags=["Extraction Runs"])


@router.get("/{run_id}", response_model=ResponseEnvelope[ExtractionRunResponse], dependencies=[Depends(require_admin)])
async def get_extraction_run(
    run_id: str,
    session: AsyncSession = Depends(get_db_session),
) -> ResponseEnvelope[ExtractionRunResponse]:
    """Retrieves status, metrics, proposed candidates, and rejected items for an extraction run."""
    try:
        run_uuid = uuid.UUID(run_id)
    except ValueError as err:
        raise NotFoundError(
            f"Invalid UUID format for run_id: {run_id}",
            code="INVALID_RUN_ID",
        ) from err

    repo = ExtractionRepository(session)
    run = await repo.get_run_by_id(run_uuid, include_details=True)
    if not run:
        raise NotFoundError(
            f"Extraction run {run_id} not found",
            code="RUN_NOT_FOUND",
        )

    candidates_list = [
        CandidateFactItem(
            candidate_id=str(c.candidate_id),
            run_id=str(c.run_id),
            subject_mention=c.subject_mention,
            subject_entity_id=str(c.subject_entity_id) if c.subject_entity_id else None,
            relation_type=c.relation_type,
            object_mention=c.object_mention,
            object_entity_id=str(c.object_entity_id) if c.object_entity_id else None,
            value_numeric=c.value_numeric,
            unit=c.unit,
            period=c.period,
            basis=c.basis,
            evidence_chunk_id=str(c.evidence_chunk_id),
            evidence_page=c.evidence_page,
            evidence_quote=c.evidence_quote,
            evidence_bbox=c.evidence_bbox,
            confidence=float(c.confidence),
            status=c.status.value,
            created_at=c.created_at,
        )
        for c in run.candidates
    ]

    rejected_list = [
        RejectedCandidateItem(
            rejection_id=str(r.rejection_id),
            run_id=str(r.run_id),
            evidence_chunk_id=str(r.evidence_chunk_id) if r.evidence_chunk_id else None,
            reason=r.reason,
            raw_candidate_json=r.raw_candidate_json,
            created_at=r.created_at,
        )
        for r in run.rejected_candidates
    ]

    response_data = ExtractionRunResponse(
        run_id=str(run.run_id),
        version_id=str(run.version_id),
        model_id=run.model_id,
        prompt_version=run.prompt_version,
        schema_version=run.schema_version,
        status=run.status.value,
        started_at=run.started_at,
        finished_at=run.finished_at,
        cost_tokens=run.cost_tokens,
        chunks_processed=run.chunks_processed,
        candidates_count=run.candidates_count,
        rejected_count=run.rejected_count,
        candidates=candidates_list,
        rejected=rejected_list,
    )

    return ok_response(data=response_data)
