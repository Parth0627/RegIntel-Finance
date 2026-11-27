from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.session import get_db_session
from app.main import app
from app.models.filings import FilingType
from app.models.indexing import Chunk, ChunkType
from app.models.parsing import Block, BlockType, Page, Table, TableCell
from app.repositories.indexing_repository import (
    IndexingRepository,
    rrf_fuse,
)
from app.services.m1_ingestion.chunking_service import ChunkingService
from app.services.m1_ingestion.embedding_service import BGESmallEmbeddingService
from app.services.m1_ingestion.registry_service import RegistryService
from app.workers.tasks import _build_index_async, _parse_document_async
from tests.conftest import admin_auth_headers

FIXTURES_DIR = Path(__file__).parent.parent / "fixtures"


@pytest.fixture
def table_pdf_path() -> Path:
    return FIXTURES_DIR / "shareholding_table.pdf"


@pytest.fixture
def text_pdf_path() -> Path:
    return FIXTURES_DIR / "text_page.pdf"


def test_rrf_math_on_known_rankings() -> None:
    """Acceptance Check D2: RRF math implements RRF(d)=sum(1/(60+rank_i(d)))."""
    c1 = Chunk(
        chunk_id="chunk-1",
        version_id="v1",
        company_id="c1",
        page_start=1,
        page_end=1,
        text="One",
        token_count=10,
        index_version="test",
    )
    c2 = Chunk(
        chunk_id="chunk-2",
        version_id="v1",
        company_id="c1",
        page_start=1,
        page_end=1,
        text="Two",
        token_count=10,
        index_version="test",
    )
    c3 = Chunk(
        chunk_id="chunk-3",
        version_id="v1",
        company_id="c1",
        page_start=1,
        page_end=1,
        text="Three",
        token_count=10,
        index_version="test",
    )

    ranking1 = [(c1, 10.0), (c2, 5.0)]
    ranking2 = [(c3, 0.95), (c1, 0.85)]

    fused = rrf_fuse([ranking1, ranking2], k=60, limit=10)

    assert len(fused) == 3
    assert fused[0][0].chunk_id == "chunk-1"
    assert fused[1][0].chunk_id == "chunk-3"
    assert fused[2][0].chunk_id == "chunk-2"

    expected_c1 = round(1.0 / 61.0 + 1.0 / 62.0, 6)
    expected_c3 = round(1.0 / 61.0, 6)
    expected_c2 = round(1.0 / 62.0, 6)

    assert fused[0][1] == expected_c1
    assert fused[1][1] == expected_c3
    assert fused[2][1] == expected_c2


def test_chunking_never_crosses_sections_and_maps_blocks() -> None:
    """Acceptance Check D3: Chunks never cross section boundaries and map to real blocks."""
    chunker = ChunkingService(target_tokens=50, max_tokens=100)

    p1 = Page(page_id="p1", version_id="v1", page_number=1, width=595.0, height=842.0)
    p2 = Page(page_id="p2", version_id="v1", page_number=2, width=595.0, height=842.0)

    b1 = Block(
        block_id="b1",
        page_id="p1",
        block_type=BlockType.PARAGRAPH,
        reading_order=0,
        text="Paragraph in section A.",
        bbox=[0, 0, 1, 1],
        section_path="Risk Factors > Section A",
    )
    b2 = Block(
        block_id="b2",
        page_id="p1",
        block_type=BlockType.PARAGRAPH,
        reading_order=1,
        text="Another paragraph in section A.",
        bbox=[0, 0, 1, 1],
        section_path="Risk Factors > Section A",
    )
    b3 = Block(
        block_id="b3",
        page_id="p2",
        block_type=BlockType.PARAGRAPH,
        reading_order=0,
        text="First paragraph in section B.",
        bbox=[0, 0, 1, 1],
        section_path="Risk Factors > Section B",
    )

    chunks = chunker.create_chunks(
        version_id="v1",
        company_id="c1",
        pages=[p1, p2],
        blocks=[b1, b2, b3],
        tables=[],
        index_version="v1.0",
    )

    assert len(chunks) == 2
    assert chunks[0].section_path == "Risk Factors > Section A"
    assert chunks[0].source_block_ids == ["b1", "b2"]
    assert chunks[0].page_start == 1
    assert chunks[0].page_end == 1

    assert chunks[1].section_path == "Risk Factors > Section B"
    assert chunks[1].source_block_ids == ["b3"]
    assert chunks[1].page_start == 2
    assert chunks[1].page_end == 2


def test_table_chunks_reconstructed_with_headers() -> None:
    """Acceptance Check D3: Table chunks have repeated headers and caption."""
    chunker = ChunkingService()
    p1 = Page(page_id="p1", version_id="v1", page_number=1, width=595.0, height=842.0)
    t1 = Table(
        table_id="t1",
        version_id="v1",
        page_id="p1",
        caption="Capitalization Table",
        bbox=[10, 10, 500, 300],
        header_rows=1,
        section_path="Capital Structure",
        part_index=0,
    )
    t1.page = p1

    c1 = TableCell(
        cell_id="c1", table_id="t1", row_idx=0, col_idx=0, text="Particulars", is_header=True
    )
    c2 = TableCell(
        cell_id="c2", table_id="t1", row_idx=0, col_idx=1, text="Amount (INR Cr)", is_header=True
    )
    c3 = TableCell(
        cell_id="c3", table_id="t1", row_idx=1, col_idx=0, text="Total Equity", is_header=False
    )
    c4 = TableCell(
        cell_id="c4", table_id="t1", row_idx=1, col_idx=1, text="1250.50", is_header=False
    )
    t1.cells = [c1, c2, c3, c4]

    chunks = chunker.create_chunks(
        version_id="v1",
        company_id="c1",
        pages=[p1],
        blocks=[],
        tables=[t1],
        index_version="v1.0",
    )

    assert len(chunks) == 1
    t_chunk = chunks[0]
    assert t_chunk.chunk_type == ChunkType.TABLE
    assert t_chunk.source_table_id == "t1"
    assert "Section: Capital Structure" in t_chunk.text
    assert "Table: Capitalization Table" in t_chunk.text
    assert "| Particulars | Amount (INR Cr) |" in t_chunk.text
    assert "| Total Equity | 1250.50 |" in t_chunk.text


@pytest.mark.asyncio
async def test_lexical_and_dense_search_with_filters(
    test_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    """Acceptance Check D2 & D4: Lexical finds exact terms, company filter isolates."""
    embedder = BGESmallEmbeddingService(use_fallback=True)

    c_waaree_text = "The Profit After Tax for the year ended March 31, 2024 grew by 35%."
    c_premier_text = "Our principal manufacturing facility is located in Hyderabad, Telangana."

    vec_waaree = embedder.embed_texts([c_waaree_text])[0]
    vec_premier = embedder.embed_texts([c_premier_text])[0]

    chunk_w = Chunk(
        chunk_id="chunk-w",
        version_id="v-waaree",
        company_id="company-waaree-id",
        page_start=15,
        page_end=15,
        section_path="Financial Information",
        chunk_type=ChunkType.TEXT,
        text=c_waaree_text,
        token_count=18,
        source_block_ids=["b-w1"],
        embedding=vec_waaree,
        index_version="test",
    )
    chunk_p = Chunk(
        chunk_id="chunk-p",
        version_id="v-premier",
        company_id="company-premier-id",
        page_start=42,
        page_end=42,
        section_path="Business Overview",
        chunk_type=ChunkType.TEXT,
        text=c_premier_text,
        token_count=14,
        source_block_ids=["b-p1"],
        embedding=vec_premier,
        index_version="test",
    )

    async with test_session_factory() as session:
        repo = IndexingRepository(session)
        session.add_all([chunk_w, chunk_p])
        await session.commit()

        # 1. Lexical search for exact financial term
        lexical_hits = await repo.search_lexical("Profit After Tax", limit=5)
        assert len(lexical_hits) >= 1
        assert lexical_hits[0][0].chunk_id == "chunk-w"

        # 2. Company Filter Isolation: search for "facility" but filter by Waaree
        # Must return empty because the facility chunk belongs to Premier
        filtered_hits = await repo.search_lexical(
            "facility", filters={"company_id": "company-waaree-id"}, limit=5
        )
        assert len(filtered_hits) == 0

        # When filtered by Premier, finds Premier chunk
        premier_hits = await repo.search_lexical(
            "facility", filters={"company_id": "company-premier-id"}, limit=5
        )
        assert len(premier_hits) == 1
        assert premier_hits[0][0].chunk_id == "chunk-p"

        # 3. Dense search finds matching vector
        dense_hits = await repo.search_dense(vec_premier, limit=5)
        assert len(dense_hits) >= 1
        assert dense_hits[0][0].chunk_id == "chunk-p"


@pytest.mark.asyncio
async def test_idempotent_rebuild_index(
    test_session_factory: async_sessionmaker[AsyncSession],
    table_pdf_path: Path,
) -> None:
    """Acceptance Check D5: Index rebuild is idempotent and replaces prior chunks."""
    # 1. Register & parse filing
    async with test_session_factory() as session:
        reg_service = RegistryService(session)
        pdf_bytes = table_pdf_path.read_bytes()
        summary, _ = await reg_service.register_filing_bytes(
            content=pdf_bytes,
            company_name="Waaree Energies Limited",
            filing_type=FilingType.DRHP,
            title="DRHP Filing",
            source_url="https://sebi.gov.in/waaree_table.pdf",
        )
        v_id = summary.version_id

    # Parse document
    with patch("app.workers.tasks.async_session_factory", test_session_factory):
        await _parse_document_async(v_id)

    # 2. First index build
    with patch("app.workers.tasks.async_session_factory", test_session_factory):
        res1 = await _build_index_async(v_id)
        assert res1["status"] == "INDEXED"

    async with test_session_factory() as session:
        c_count1 = await session.scalar(
            select(func.count(Chunk.chunk_id)).where(Chunk.version_id == v_id)
        )
        assert c_count1 > 0

    # 3. Second index build (idempotent rebuild)
    with patch("app.workers.tasks.async_session_factory", test_session_factory):
        res2 = await _build_index_async(v_id)
        assert res2["status"] == "INDEXED"

    async with test_session_factory() as session:
        c_count2 = await session.scalar(
            select(func.count(Chunk.chunk_id)).where(Chunk.version_id == v_id)
        )

    assert c_count1 == c_count2


@pytest.mark.asyncio
async def test_indexing_and_debug_search_endpoints(
    test_session_factory: async_sessionmaker[AsyncSession],
    text_pdf_path: Path,
) -> None:
    """Acceptance Check D1/D2: POST /index enqueues, GET /debug/search returns scores and chunks."""
    # 1. Register & parse document
    async with test_session_factory() as session:
        reg_service = RegistryService(session)
        pdf_bytes = text_pdf_path.read_bytes()
        summary, _ = await reg_service.register_filing_bytes(
            content=pdf_bytes,
            company_name="Waaree Energies Limited",
            filing_type=FilingType.DRHP,
            title="DRHP Risk Filing",
            source_url="https://sebi.gov.in/waaree_risk.pdf",
        )
        v_id = summary.version_id

    with patch("app.workers.tasks.async_session_factory", test_session_factory):
        await _parse_document_async(v_id)

    async def override_get_db_session():
        async with test_session_factory() as session:
            yield session

    app.dependency_overrides[get_db_session] = override_get_db_session

    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test", headers=admin_auth_headers()) as client:
            # 2. Test POST /v1/filings/{version_id}/index
            mock_task = MagicMock()
            mock_task.id = "mock-index-job-5678"

            with patch("app.workers.tasks.build_index.delay", return_value=mock_task):
                resp = await client.post(f"/v1/filings/{v_id}/index")
                assert resp.status_code == 200
                data = resp.json()
                assert data["status"] == "ok"
                assert data["data"]["job_id"] == "mock-index-job-5678"
                assert data["data"]["version_id"] == v_id

            # Directly build index
            with patch("app.workers.tasks.async_session_factory", test_session_factory):
                await _build_index_async(v_id)

            # 3. Test GET /v1/debug/search?q=polysilicon&mode=hybrid
            debug_resp = await client.get("/v1/debug/search?q=polysilicon&mode=hybrid")
            assert debug_resp.status_code == 200
            s_data = debug_resp.json()["data"]
            assert s_data["query"] == "polysilicon"
            assert s_data["mode"] == "hybrid"
            assert s_data["total_hits"] >= 1
            hit = s_data["hits"][0]
            assert "polysilicon" in hit["text"].lower()
            assert hit["page_start"] == 1
            assert len(hit["source_block_ids"]) > 0
    finally:
        app.dependency_overrides.clear()
