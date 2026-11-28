from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import get_settings
from app.db.session import get_db_session
from app.main import app
from app.models.filings import DocumentVersion, DocumentVersionStatus, FilingType
from app.models.parsing import Block, Page, Table, TableCell
from app.services.m1_ingestion.parsing_service import ParsingService
from app.services.m1_ingestion.registry_service import RegistryService
from app.workers.tasks import _parse_document_async
from tests.conftest import admin_auth_headers

FIXTURES_DIR = Path(__file__).parent.parent / "fixtures"
settings = get_settings()


@pytest.fixture
def text_pdf_path() -> Path:
    return FIXTURES_DIR / "text_page.pdf"


@pytest.fixture
def table_pdf_path() -> Path:
    return FIXTURES_DIR / "shareholding_table.pdf"


@pytest.fixture
def scanned_pdf_path() -> Path:
    return FIXTURES_DIR / "scanned_page.pdf"


@pytest.fixture
def corrupt_pdf_path() -> Path:
    return FIXTURES_DIR / "corrupt.pdf"


@pytest.mark.asyncio
async def test_parse_text_page_reading_order_and_sections(text_pdf_path: Path) -> None:
    """Acceptance Check C2: Spot-check text, page number (1-based), and section_path."""
    service = ParsingService()
    pages, blocks, tables, cells = service.parse_document(text_pdf_path, "version-text-001")

    assert len(pages) == 1
    assert pages[0].page_number == 1  # 1-based (aligns with PDF.js)
    assert pages[0].width > 0
    assert pages[0].height > 0
    assert pages[0].ocr_used is False

    assert len(blocks) >= 4
    # Check reading order is strictly sequential
    reading_orders = [b.reading_order for b in blocks]
    assert reading_orders == list(range(len(blocks)))

    # Verify heading and section hierarchy
    heading_blocks = [b for b in blocks if b.block_type.value == "heading"]
    assert len(heading_blocks) >= 1
    assert "SECTION I: RISK FACTORS" in heading_blocks[0].text

    # Verify downstream blocks inherit section_path
    list_blocks = [b for b in blocks if b.block_type.value == "list_item"]
    assert len(list_blocks) >= 2
    for b in list_blocks:
        assert "SECTION I: RISK FACTORS" in b.section_path
        assert len(b.bbox) == 4


@pytest.mark.asyncio
async def test_parse_table_and_split_with_repeated_headers(table_pdf_path: Path) -> None:
    """Acceptance Check C3: Large table keeps rows/columns with headers intact after split."""
    service = ParsingService()
    pages, blocks, tables, cells = service.parse_document(table_pdf_path, "version-table-001")

    assert len(pages) >= 1
    assert len(tables) >= 2  # Root table + split child parts

    # Find root table (part_index 0) and split parts (part_index >= 1)
    root_tables = [t for t in tables if t.part_index == 0]
    split_parts = [t for t in tables if t.part_index >= 1]

    assert len(root_tables) >= 1
    assert len(split_parts) >= 1

    # Check child part links to parent table
    for child in split_parts:
        assert child.parent_table_id == root_tables[0].table_id

    # Verify repeated headers in child part cells
    part1 = split_parts[0]
    part1_cells = [c for c in cells if c.table_id == part1.table_id]
    header_cells = [c for c in part1_cells if c.is_header]

    assert len(header_cells) == 4  # 4 columns in header
    header_texts = [c.text for c in sorted(header_cells, key=lambda x: x.col_idx)]
    assert header_texts == ["Category", "Name of Shareholder", "No. of Shares", "Percentage (%)"]

    # Verify data cells in child part
    data_cells = [c for c in part1_cells if not c.is_header]
    assert len(data_cells) > 0


@pytest.mark.asyncio
async def test_ocr_fallback_on_scanned_page(scanned_pdf_path: Path) -> None:
    """Acceptance Check C5: Scanned or poor page is flagged and OCR confidence recorded."""
    service = ParsingService()
    pages, blocks, tables, cells = service.parse_document(scanned_pdf_path, "version-scan-001")

    assert len(pages) == 1
    assert pages[0].ocr_used is True
    assert pages[0].ocr_confidence is not None
    assert pages[0].ocr_confidence > 0.0

    # Test flagging logic when OCR confidence is below threshold
    with patch.object(service, "_run_ocr_on_image", return_value=("poor text", 45.0)):
        pages_low, _, _, _ = service.parse_document(scanned_pdf_path, "version-scan-low")
        assert pages_low[0].ocr_used is True
        assert pages_low[0].ocr_confidence == 45.0
        assert pages_low[0].text_quality_flag == "LOW_OCR"


@pytest.mark.asyncio
async def test_idempotent_reparse(
    test_session_factory: async_sessionmaker[AsyncSession],
    table_pdf_path: Path,
) -> None:
    """Acceptance Check C4: Re-running parse produces identical row counts (idempotent)."""
    # 1. Register document version in DB
    async with test_session_factory() as session:
        reg_service = RegistryService(session)
        pdf_bytes = table_pdf_path.read_bytes()
        summary, _ = await reg_service.register_filing_bytes(
            content=pdf_bytes,
            company_name="Waaree Energies Limited",
            filing_type=FilingType.DRHP,
            title="Draft Red Herring Prospectus",
            source_url="https://sebi.gov.in/waaree_table.pdf",
        )
        v_id = summary.version_id

    # 2. First Parse Run
    with patch("app.workers.tasks.async_session_factory", test_session_factory):
        res1 = await _parse_document_async(v_id)
        assert res1["status"] == "PARSED"

    async with test_session_factory() as session:
        p_count1 = await session.scalar(
            select(func.count(Page.page_id)).where(Page.version_id == v_id)
        )
        b_count1 = await session.scalar(
            select(func.count(Block.block_id)).where(
                Block.page_id.in_(select(Page.page_id).where(Page.version_id == v_id))
            )
        )
        t_count1 = await session.scalar(
            select(func.count(Table.table_id)).where(Table.version_id == v_id)
        )
        c_count1 = await session.scalar(
            select(func.count(TableCell.cell_id)).where(
                TableCell.table_id.in_(select(Table.table_id).where(Table.version_id == v_id))
            )
        )

    # 3. Second Parse Run (Idempotent re-run)
    with patch("app.workers.tasks.async_session_factory", test_session_factory):
        res2 = await _parse_document_async(v_id)
        assert res2["status"] == "PARSED"

    async with test_session_factory() as session:
        p_count2 = await session.scalar(
            select(func.count(Page.page_id)).where(Page.version_id == v_id)
        )
        b_count2 = await session.scalar(
            select(func.count(Block.block_id)).where(
                Block.page_id.in_(select(Page.page_id).where(Page.version_id == v_id))
            )
        )
        t_count2 = await session.scalar(
            select(func.count(Table.table_id)).where(Table.version_id == v_id)
        )
        c_count2 = await session.scalar(
            select(func.count(TableCell.cell_id)).where(
                TableCell.table_id.in_(select(Table.table_id).where(Table.version_id == v_id))
            )
        )

    # Counts must be completely identical without accumulation or orphaned rows
    assert p_count1 == p_count2
    assert b_count1 == b_count2
    assert t_count1 == t_count2
    assert c_count1 == c_count2


@pytest.mark.asyncio
async def test_failure_on_corrupt_pdf(
    test_session_factory: async_sessionmaker[AsyncSession],
    corrupt_pdf_path: Path,
) -> None:
    """Acceptance Check C6: Corrupt PDF ends FAILED with zero partial rows."""
    # 1. Register corrupt PDF
    async with test_session_factory() as session:
        reg_service = RegistryService(session)
        corrupt_bytes = corrupt_pdf_path.read_bytes()
        summary, _ = await reg_service.register_filing_bytes(
            content=corrupt_bytes,
            company_name="Corrupt Company Limited",
            filing_type=FilingType.DRHP,
            title="Corrupt Filing",
            source_url="https://sebi.gov.in/corrupt.pdf",
        )
        v_id = summary.version_id

    # 2. Trigger parse and expect failure
    with patch("app.workers.tasks.async_session_factory", test_session_factory):
        with pytest.raises(Exception, match=r".+"):
            await _parse_document_async(v_id)

    # Verify status is FAILED
    async with test_session_factory() as session:
        stmt = select(DocumentVersion).where(DocumentVersion.version_id == v_id)
        version = (await session.execute(stmt)).scalar_one()
        assert version.status == DocumentVersionStatus.FAILED

        # Verify no partial rows exist in page or table
        p_count = await session.scalar(
            select(func.count(Page.page_id)).where(Page.version_id == v_id)
        )
        t_count = await session.scalar(
            select(func.count(Table.table_id)).where(Table.version_id == v_id)
        )
        assert p_count == 0
        assert t_count == 0


@pytest.mark.asyncio
async def test_parsing_api_endpoints_and_job_status(
    test_session_factory: async_sessionmaker[AsyncSession],
    text_pdf_path: Path,
) -> None:
    """Acceptance Check C7: Parsing runs in worker, API returns job id immediately."""
    # 1. Register filing
    async with test_session_factory() as session:
        reg_service = RegistryService(session)
        pdf_bytes = text_pdf_path.read_bytes()
        summary, _ = await reg_service.register_filing_bytes(
            content=pdf_bytes,
            company_name="Premier Energies Limited",
            filing_type=FilingType.RHP,
            title="Premier Energies RHP",
            source_url="https://sebi.gov.in/premier_rhp.pdf",
        )
        v_id = summary.version_id

    async def override_get_db_session():
        async with test_session_factory() as session:
            yield session

    app.dependency_overrides[get_db_session] = override_get_db_session

    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test", headers=admin_auth_headers()) as client:
            mock_task = MagicMock()
            mock_task.id = "mock-job-uuid-1234"

            with patch("app.workers.tasks.parse_document.delay", return_value=mock_task):
                resp = await client.post(f"/v1/filings/{v_id}/parse")
                assert resp.status_code == 200
                data = resp.json()
                assert data["status"] == "ok"
                assert data["data"]["job_id"] == "mock-job-uuid-1234"
                assert data["data"]["version_id"] == v_id

            # Directly run parse so database has pages/blocks/tables
            with patch("app.workers.tasks.async_session_factory", test_session_factory):
                await _parse_document_async(v_id)

            # GET /v1/filings/{version_id}/pages/1
            page_resp = await client.get(f"/v1/filings/{v_id}/pages/1")
            assert page_resp.status_code == 200
            p_data = page_resp.json()["data"]
            assert p_data["page_number"] == 1
            assert len(p_data["blocks"]) > 0
            assert p_data["blocks"][0]["reading_order"] == 0

            # Non-existent page 999 returns 404
            p404_resp = await client.get(f"/v1/filings/{v_id}/pages/999")
            assert p404_resp.status_code == 404
            assert p404_resp.json()["status"] == "error"

            # Mock celery AsyncResult for GET /v1/jobs/{job_id}
            with patch("app.api.v1.jobs.AsyncResult") as mock_async_res:
                mock_res_instance = MagicMock()
                mock_res_instance.status = "SUCCESS"
                mock_res_instance.result = {"version_id": v_id, "status": "PARSED", "page_count": 1}
                mock_async_res.return_value = mock_res_instance

                job_resp = await client.get("/v1/jobs/mock-job-uuid-1234")
                assert job_resp.status_code == 200
                j_data = job_resp.json()["data"]
                assert j_data["job_id"] == "mock-job-uuid-1234"
                assert j_data["status"] == "SUCCESS"
                assert j_data["result"]["page_count"] == 1
    finally:
        app.dependency_overrides.clear()
