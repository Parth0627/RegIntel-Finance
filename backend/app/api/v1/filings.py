from pathlib import Path

import aiofiles
from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.envelope import ResponseEnvelope, create_envelope, ok_response
from app.core.errors import ValidationError
from app.db.session import get_db_session
from app.models.filings import FilingType
from app.schemas.extraction import DryRunResponse, ExtractJobResponse, ExtractRequest
from app.schemas.filings import (
    DocumentVersionSummary,
    FilingChainResponse,
    FilingRegistrationJSON,
)
from app.schemas.indexing import IndexJobResponse
from app.schemas.parsing import PageResponse, ParseJobResponse, TableResponse
from app.schemas.validation import ValidateFilingResponse
from app.services.m1_ingestion.registry_service import RegistryService
from app.api.deps_auth import public, require_admin

router = APIRouter(prefix="/filings", tags=["Filings"])


@router.post("", response_model=ResponseEnvelope[DocumentVersionSummary], dependencies=[Depends(require_admin)])
async def register_filing(
    file: UploadFile | None = File(None),
    company_name: str | None = Form(None),
    filing_type: FilingType | None = Form(None),
    title: str | None = Form(None),
    source_url: str | None = Form(None),
    cin: str | None = Form(None),
    isin: str | None = Form(None),
    sector: str = Form("Renewable Energy"),
    supersedes_version_id: str | None = Form(None),
    version_label: str = Form("v1"),
    session: AsyncSession = Depends(get_db_session),
) -> ResponseEnvelope[DocumentVersionSummary]:
    """Registers an original regulatory filing PDF via multipart upload."""
    if not file:
        raise ValidationError("Missing file in multipart upload", code="MISSING_FILE")
    if not company_name or not filing_type or not title or not source_url:
        raise ValidationError(
            "Missing required form fields (company_name, filing_type, title, source_url)",
            code="MISSING_FORM_FIELDS",
        )

    content = await file.read()
    service = RegistryService(session)

    summary, is_duplicate = await service.register_filing_bytes(
        content=content,
        company_name=company_name,
        filing_type=filing_type,
        title=title,
        source_url=source_url,
        cin=cin,
        isin=isin,
        sector=sector,
        supersedes_version_id=supersedes_version_id,
        version_label=version_label,
    )

    warnings: list[dict[str, str]] = []
    if is_duplicate:
        warnings.append(
            {
                "code": "duplicate_upload",
                "message": "Filing with identical sha256 already registered for this document",
            }
        )

    return create_envelope(
        status="ok",
        data=summary,
        warnings=warnings,
    )


@router.post("/json", response_model=ResponseEnvelope[DocumentVersionSummary], dependencies=[Depends(require_admin)])
async def register_filing_from_path(
    payload: FilingRegistrationJSON,
    session: AsyncSession = Depends(get_db_session),
) -> ResponseEnvelope[DocumentVersionSummary]:
    """Registers an original filing by reading bytes from a local file path (for seeding/CLI)."""
    file_path = Path(payload.file_path).resolve()
    if not file_path.exists() or not file_path.is_file():
        raise ValidationError(
            f"File path does not exist: {payload.file_path}",
            code="FILE_NOT_FOUND",
        )

    async with aiofiles.open(file_path, "rb") as f:
        content = await f.read()

    service = RegistryService(session)
    summary, is_duplicate = await service.register_filing_bytes(
        content=content,
        company_name=payload.company_name,
        filing_type=payload.filing_type,
        title=payload.title,
        source_url=payload.source_url,
        cin=payload.cin,
        isin=payload.isin,
        sector=payload.sector,
        supersedes_version_id=payload.supersedes_version_id,
        version_label=payload.version_label,
    )

    warnings: list[dict[str, str]] = []
    if is_duplicate:
        warnings.append(
            {
                "code": "duplicate_upload",
                "message": "Filing with identical sha256 already registered for this document",
            }
        )

    return create_envelope(
        status="ok",
        data=summary,
        warnings=warnings,
    )


@router.get("/{version_id}", response_model=ResponseEnvelope[FilingChainResponse], dependencies=[Depends(public)])
async def get_filing(
    version_id: str,
    session: AsyncSession = Depends(get_db_session),
) -> ResponseEnvelope[FilingChainResponse]:
    """Retrieves document version metadata and its full supersedes lineage chain."""
    service = RegistryService(session)
    chain_response = await service.get_filing_chain(version_id)
    return ok_response(data=chain_response)


@router.get("/{version_id}/pdf", dependencies=[Depends(public)])
async def get_filing_pdf(
    version_id: str,
    request: Request,
    session: AsyncSession = Depends(get_db_session),
):
    """Streams the immutable PDF binary for in-browser inspection, supporting HTTP Range."""
    from fastapi.responses import FileResponse, Response

    from app.core.errors import NotFoundError
    from app.repositories.filings_repository import FilingsRepository
    from app.services.m1_ingestion.storage import LocalFileSystemStorage

    repo = FilingsRepository(session)
    version = await repo.get_version(version_id)
    if not version:
        raise NotFoundError(
            f"Document version {version_id} not found",
            code="DOCUMENT_VERSION_NOT_FOUND",
        )

    storage = LocalFileSystemStorage()
    file_path = storage.get_file_path(version.storage_ref)
    if not file_path.exists():
        raise NotFoundError(
            f"PDF file for version {version_id} not found in storage",
            code="FILE_NOT_FOUND",
        )

    file_size = file_path.stat().st_size
    range_header = request.headers.get("range")

    if range_header and range_header.startswith("bytes="):
        # Handle HTTP 206 Partial Content for PDF.js range streaming
        range_val = range_header.replace("bytes=", "").strip()
        parts = range_val.split("-")
        start = int(parts[0]) if parts[0] else 0
        end = int(parts[1]) if len(parts) > 1 and parts[1] else file_size - 1
        end = min(end, file_size - 1)
        length = end - start + 1

        with open(file_path, "rb") as f:
            f.seek(start)
            data = f.read(length)

        headers = {
            "Content-Range": f"bytes {start}-{end}/{file_size}",
            "Accept-Ranges": "bytes",
            "Content-Length": str(length),
            "Content-Type": "application/pdf",
        }
        return Response(content=data, status_code=206, headers=headers)

    return FileResponse(
        path=str(file_path),
        media_type="application/pdf",
        filename=f"{version_id}.pdf",
        headers={"Accept-Ranges": "bytes"},
    )


@router.post("/{version_id}/parse", response_model=ResponseEnvelope[ParseJobResponse], dependencies=[Depends(require_admin)])
async def enqueue_parse_job(
    version_id: str,
    session: AsyncSession = Depends(get_db_session),
) -> ResponseEnvelope[ParseJobResponse]:
    """Enqueues an asynchronous parsing task for a registered filing PDF."""
    from app.core.errors import NotFoundError
    from app.repositories.filings_repository import FilingsRepository
    from app.schemas.parsing import ParseJobResponse
    from app.workers.tasks import parse_document

    repo = FilingsRepository(session)
    version = await repo.get_version(version_id)
    if not version:
        raise NotFoundError(
            f"Document version {version_id} not found",
            code="DOCUMENT_VERSION_NOT_FOUND",
        )

    task = parse_document.delay(version_id)
    return ok_response(
        data=ParseJobResponse(
            job_id=task.id,
            version_id=version_id,
            status="PENDING",
            message="Document parsing task enqueued successfully",
        )
    )


@router.get("/{version_id}/pages/{n}", response_model=ResponseEnvelope[PageResponse], dependencies=[Depends(public)])
async def get_filing_page(
    version_id: str,
    n: int,
    session: AsyncSession = Depends(get_db_session),
) -> ResponseEnvelope[PageResponse]:
    """Retrieves structured blocks and metadata for a 1-based page of a parsed filing."""
    from app.core.errors import NotFoundError
    from app.repositories.parsing_repository import ParsingRepository
    from app.schemas.parsing import BlockResponse, PageResponse

    repo = ParsingRepository(session)
    page = await repo.get_page_with_blocks(version_id=version_id, page_number=n)
    if not page:
        raise NotFoundError(
            f"Page {n} not found for document version {version_id}",
            code="PAGE_NOT_FOUND",
        )

    block_responses = [
        BlockResponse(
            block_id=b.block_id,
            page_id=b.page_id,
            block_type=b.block_type,
            reading_order=b.reading_order,
            text=b.text,
            bbox=b.bbox,
            section_path=b.section_path,
        )
        for b in page.blocks
    ]

    page_data = PageResponse(
        page_id=page.page_id,
        version_id=page.version_id,
        page_number=page.page_number,
        width=page.width,
        height=page.height,
        ocr_used=page.ocr_used,
        ocr_confidence=page.ocr_confidence,
        text_quality_flag=page.text_quality_flag,
        blocks=block_responses,
    )
    return ok_response(data=page_data)


@router.get("/{version_id}/tables/{table_id}", response_model=ResponseEnvelope[TableResponse], dependencies=[Depends(public)])
async def get_filing_table(
    version_id: str,
    table_id: str,
    session: AsyncSession = Depends(get_db_session),
) -> ResponseEnvelope[TableResponse]:
    """Retrieves structured table grid and cell elements for a parsed table."""
    from app.core.errors import NotFoundError
    from app.repositories.parsing_repository import ParsingRepository
    from app.schemas.parsing import TableCellResponse, TableResponse

    repo = ParsingRepository(session)
    table = await repo.get_table_with_cells(table_id)
    if not table or table.version_id != version_id:
        raise NotFoundError(
            f"Table {table_id} not found for document version {version_id}",
            code="TABLE_NOT_FOUND",
        )

    cells_response = [
        TableCellResponse(
            cell_id=c.cell_id,
            table_id=c.table_id,
            row_idx=c.row_idx,
            col_idx=c.col_idx,
            rowspan=c.rowspan,
            colspan=c.colspan,
            text=c.text,
            is_header=c.is_header,
            bbox=c.bbox,
        )
        for c in table.cells
    ]

    # Reconstruct 2D grid matrix
    grid: list[list[str]] = []
    if table.cells:
        max_r = max(c.row_idx for c in table.cells)
        max_c = max(c.col_idx for c in table.cells)
        grid = [["" for _ in range(max_c + 1)] for _ in range(max_r + 1)]
        for c in table.cells:
            if c.row_idx <= max_r and c.col_idx <= max_c:
                grid[c.row_idx][c.col_idx] = c.text

    table_data = TableResponse(
        table_id=table.table_id,
        version_id=table.version_id,
        page_id=table.page_id,
        caption=table.caption,
        bbox=table.bbox,
        header_rows=table.header_rows,
        section_path=table.section_path,
        part_index=table.part_index,
        parent_table_id=table.parent_table_id,
        cells=cells_response,
        grid=grid,
    )
    return ok_response(data=table_data)


@router.post("/{version_id}/index", response_model=ResponseEnvelope[IndexJobResponse], dependencies=[Depends(require_admin)])
async def enqueue_index_job(
    version_id: str,
    session: AsyncSession = Depends(get_db_session),
) -> ResponseEnvelope[IndexJobResponse]:
    """Enqueues an asynchronous task to generate structure-aware chunks and vector index."""
    from app.core.errors import NotFoundError
    from app.repositories.filings_repository import FilingsRepository
    from app.workers.tasks import build_index

    repo = FilingsRepository(session)
    version = await repo.get_version_by_id(version_id)
    if not version:
        raise NotFoundError(
            f"Document version {version_id} not found",
            code="DOCUMENT_VERSION_NOT_FOUND",
        )

    task = build_index.delay(version_id)
    return ok_response(
        data=IndexJobResponse(
            job_id=task.id,
            version_id=version_id,
            status="PENDING",
            message="Document indexing task enqueued successfully",
        )
    )


@router.post(
    "/{version_id}/extract",
    response_model=ResponseEnvelope[ExtractJobResponse | DryRunResponse], dependencies=[Depends(require_admin)],
)
async def extract_filing_candidates(
    version_id: str,
    request: ExtractRequest | None = None,
    session: AsyncSession = Depends(get_db_session),
) -> ResponseEnvelope[ExtractJobResponse | DryRunResponse]:
    """Initiates candidate extraction over a filing's chunks, or runs cost/dry-run analysis."""
    import uuid

    from app.core.errors import NotFoundError
    from app.repositories.filings_repository import FilingsRepository
    from app.services.m1_extraction.extraction_service import ExtractionService
    from app.workers.tasks import extract_candidates

    req = request or ExtractRequest()
    repo = FilingsRepository(session)
    version = await repo.get_version_by_id(version_id)
    if not version:
        raise NotFoundError(
            f"Document version {version_id} not found",
            code="DOCUMENT_VERSION_NOT_FOUND",
        )

    # Dry run mode: synchronous preview without LLM costs or DB persistence
    if req.dry_run:
        service = ExtractionService(session)
        dry_run_data = await service.dry_run_extraction(uuid.UUID(version_id), req)
        return ok_response(data=dry_run_data)

    task = extract_candidates.delay(version_id, req.model_dump())
    return ok_response(
        data=ExtractJobResponse(
            job_id=task.id,
            version_id=version_id,
            status="PENDING",
            message="Candidate extraction task enqueued successfully",
        )
    )


@router.post(
    "/{version_id}/validate",
    response_model=ResponseEnvelope[ValidateFilingResponse],
    summary="Validate candidate facts for a filing version", dependencies=[Depends(require_admin)],
)
async def validate_filing_candidates(
    version_id: str,
    session: AsyncSession = Depends(get_db_session),
) -> ResponseEnvelope[ValidateFilingResponse]:
    """Runs deterministic validation checks across all candidate facts for a filing version."""
    from app.core.errors import NotFoundError
    from app.repositories.entity_repository import EntityRepository
    from app.repositories.filings_repository import FilingsRepository
    from app.repositories.validation_repository import ValidationRepository
    from app.schemas.validation import ValidateFilingResponse
    from app.services.m1_validation.validation_service import ValidationService

    filings_repo = FilingsRepository(session)
    version = await filings_repo.get_version_by_id(version_id)
    if not version:
        raise NotFoundError("DocumentVersion", version_id)

    val_repo = ValidationRepository(session)
    entity_repo = EntityRepository(session)
    service = ValidationService(val_repo, entity_repo)

    candidates = await val_repo.get_candidates_by_version(version_id)
    filing_date = version.document.filing_date if version.document else None

    stats = await service.validate_version_candidates(
        candidates=candidates,
        version_id=version_id,
        filing_date=filing_date,
    )

    return ok_response(
        ValidateFilingResponse(
            version_id=version_id,
            total_candidates=stats["total_candidates"],
            accepted_count=stats["accepted_count"],
            rejected_count=stats["rejected_count"],
            conflict_count=stats["conflict_count"],
            needs_review_count=stats["needs_review_count"],
        )
    )
