"""Evidence grounded passage and page inspection endpoints."""

import io
from typing import Annotated

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.envelope import ResponseEnvelope, ok_response
from app.core.errors import NotFoundError
from app.db.session import get_db_session
from app.repositories.filings_repository import FilingsRepository
from app.schemas.facts import EvidenceDetailResponse
from app.services.m1_facts.facts_service import FactsService
from app.services.m1_ingestion.storage import LocalFileSystemStorage
from app.api.deps_auth import public

# Read-only, open to everyone
router = APIRouter(prefix="/evidence", tags=["Evidence & Provenance"], dependencies=[Depends(public)])


@router.get(
    "/{evidence_id}",
    response_model=ResponseEnvelope[EvidenceDetailResponse],
    status_code=status.HTTP_200_OK,
    summary="Get grounded evidence detail and source PDF reference",
)
async def get_evidence_by_id(
    evidence_id: str,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> ResponseEnvelope[EvidenceDetailResponse]:
    """Retrieves document version, page coordinates, verbatim quote, and application PDF URL."""
    service = FactsService(session)
    evidence = await service.get_evidence_detail(evidence_id)
    return ok_response(data=evidence, evidence_ids=[evidence_id])


@router.get(
    "/{evidence_id}/page-image",
    summary="Render preview image of the evidence source page",
    responses={
        200: {"content": {"image/png": {}}, "description": "Rendered PNG preview of source page"},
        404: {"description": "Evidence or underlying PDF file not found"},
    },
)
async def get_evidence_page_image(
    evidence_id: str,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> Response:
    """Renders the source PDF page containing the evidence passage to a PNG image."""
    service = FactsService(session)
    evidence = await service.get_evidence_detail(evidence_id)

    filings_repo = FilingsRepository(session)
    version = await filings_repo.get_version(evidence.version_id)
    if not version:
        raise NotFoundError(
            f"Document version '{evidence.version_id}' not found", code="DOCUMENT_VERSION_NOT_FOUND"
        )

    storage = LocalFileSystemStorage()
    file_path = storage.get_file_path(version.storage_ref)
    if not file_path.exists():
        raise NotFoundError(
            f"PDF file for evidence '{evidence_id}' not found on disk", code="FILE_NOT_FOUND"
        )

    try:
        import pypdfium2 as pdfium

        pdf = pdfium.PdfDocument(str(file_path))
        page_idx = max(0, evidence.page - 1)
        if page_idx >= len(pdf):
            raise NotFoundError(
                f"Page {evidence.page} exceeds PDF page count {len(pdf)}", code="PAGE_OUT_OF_BOUNDS"
            )

        page = pdf.get_page(page_idx)
        pil_image = page.render(scale=2.0).to_pil()
        buf = io.BytesIO()
        pil_image.save(buf, format="PNG")
        return Response(content=buf.getvalue(), media_type="image/png")
    except Exception as exc:
        raise NotFoundError(f"Could not render page image: {exc}", code="RENDER_FAILED") from exc
