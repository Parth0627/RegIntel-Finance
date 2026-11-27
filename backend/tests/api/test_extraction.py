import uuid
from decimal import Decimal
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.session import get_db_session
from app.main import app
from app.models.extraction import CandidateFact, CandidateStatus, RejectedCandidate
from app.models.filings import Company, Document, DocumentVersion, DocumentVersionStatus, FilingType
from app.models.indexing import Chunk, ChunkType
from app.schemas.extraction import ExtractRequest, RawCandidateFact
from app.services.m1_extraction.chunk_selector import ChunkPrioritizer
from app.services.m1_extraction.extraction_service import ExtractionService
from app.services.m1_extraction.gemini_service import (
    GeminiExtractionService,
)
from app.services.m1_extraction.guard_service import PostLLMGuard
from app.services.m1_extraction.rule_matcher import (
    IndianCorporateRuleMatcher,
    parse_numeric_decimal,
)
from tests.conftest import admin_auth_headers


def test_rule_matcher_patterns_and_decimal_parsing() -> None:
    """Acceptance Check E1/E2: spaCy/Regex patterns extract Indian corporate entities,
    CIN, ISIN, %, amounts, and dates.
    """
    matcher = IndianCorporateRuleMatcher()
    sample_text = (
        "Adani Green Energy Limited (CIN: L67190MH2007PLC174823, ISIN: INE002A01018) "
        "holds 51.25% equity in Acme Solar Holdings Private Limited. "
        "Total borrowing was Rs. 1,450.50 crore from State Bank of India as at March 31, 2025. "
        "The subsidiary Green Power LLP generated revenue of INR 25.50 lakh in FY2024-25."
    )

    mentions = matcher.extract_mentions(sample_text)
    labels = {m.label for m in mentions}
    assert "COMPANY" in labels
    assert "CIN" in labels
    assert "ISIN" in labels
    assert "PERCENT" in labels
    assert "MONEY" in labels
    assert "FISCAL_PERIOD" in labels

    # Check company mentions
    companies = [m.text for m in mentions if m.label == "COMPANY"]
    assert any("Adani Green Energy Limited" in c for c in companies)
    assert any("Acme Solar Holdings Private Limited" in c for c in companies)
    assert any("Green Power LLP" in c for c in companies)

    # Check CIN and ISIN
    cins = [m.text for m in mentions if m.label == "CIN"]
    assert "L67190MH2007PLC174823" in cins
    isins = [m.text for m in mentions if m.label == "ISIN"]
    assert "INE002A01018" in isins

    # Check percent parsing to Decimal
    percent_mentions = [m for m in mentions if m.label == "PERCENT"]
    assert len(percent_mentions) >= 1
    assert percent_mentions[0].value_numeric == Decimal("51.25")
    assert percent_mentions[0].unit == "%"

    # Check crore and lakh parsing to Decimal
    money_mentions = [m for m in mentions if m.label == "MONEY"]
    assert len(money_mentions) >= 2
    # 1450.50 crore = 1450.50 * 10^7 = 14505000000
    crore_val = parse_numeric_decimal("1,450.50", "crore")
    assert crore_val == Decimal("14505000000")
    # 25.50 lakh = 25.50 * 10^5 = 2550000
    lakh_val = parse_numeric_decimal("25.50", "lakh")
    assert lakh_val == Decimal("2550000")


def test_quote_substring_guard_verbatim_vs_hallucinated() -> None:
    """Acceptance Check E2 & E3: Verbatim quote passes; hallucinated quote is rejected."""
    chunk_text = (
        "Tata Power Renewable Energy Limited is a wholly owned subsidiary of "
        "The Tata Power Company Limited, holding 100% of total paid-up share capital."
    )
    chunk_id = str(uuid.uuid4())
    run_id = str(uuid.uuid4())

    # Case 1: Verbatim quote (valid)
    valid_cand = RawCandidateFact(
        subject="The Tata Power Company Limited",
        relation_type="OWNS",
        object="Tata Power Renewable Energy Limited",
        value="100",
        unit="%",
        evidence_quote=(
            "Tata Power Renewable Energy Limited is a wholly owned subsidiary of "
            "The Tata Power Company Limited"
        ),
    )
    res_valid = PostLLMGuard.validate_candidate(
        raw_candidate=valid_cand,
        expected_chunk_id=chunk_id,
        chunk_text=chunk_text,
        chunk_page=14,
        run_id=run_id,
        supplied_chunk_ids={chunk_id},
    )
    assert res_valid.is_valid is True
    assert res_valid.candidate_data is not None
    assert res_valid.candidate_data["status"] == CandidateStatus.CANDIDATE
    assert res_valid.candidate_data["value_numeric"] == Decimal("100")

    # Case 2: Hallucinated quote (rejected)
    fake_cand = RawCandidateFact(
        subject="The Tata Power Company Limited",
        relation_type="OWNS",
        object="Tata Power Renewable Energy Limited",
        evidence_quote="Tata Power owns 100% equity shares in its subsidiary company",
    )
    res_fake = PostLLMGuard.validate_candidate(
        raw_candidate=fake_cand,
        expected_chunk_id=chunk_id,
        chunk_text=chunk_text,
        chunk_page=14,
        run_id=run_id,
        supplied_chunk_ids={chunk_id},
    )
    assert res_fake.is_valid is False
    assert "QUOTE_NOT_SUBSTRING" in (res_fake.rejection_reason or "")
    assert res_fake.rejected_data is not None
    assert res_fake.rejected_data["reason"] == "QUOTE_NOT_SUBSTRING"


def test_closed_relation_set_guard() -> None:
    """Acceptance Check E3: Relations outside closed set are rejected."""
    chunk_text = "Deloitte Haskins & Sells LLP audits ABC Power Limited for FY2024."
    chunk_id = str(uuid.uuid4())
    run_id = str(uuid.uuid4())

    # Allowed relation: AUDITS
    valid_cand = RawCandidateFact(
        subject="Deloitte Haskins & Sells LLP",
        relation_type="AUDITS",
        object="ABC Power Limited",
        evidence_quote="Deloitte Haskins & Sells LLP audits ABC Power Limited",
    )
    res_valid = PostLLMGuard.validate_candidate(
        raw_candidate=valid_cand,
        expected_chunk_id=chunk_id,
        chunk_text=chunk_text,
        chunk_page=1,
        run_id=run_id,
        supplied_chunk_ids={chunk_id},
    )
    assert res_valid.is_valid is True

    # Hallucinated relation: PARTNER_OF (not in closed set)
    invalid_cand = RawCandidateFact(
        subject="Deloitte Haskins & Sells LLP",
        relation_type="PARTNER_OF",
        object="ABC Power Limited",
        evidence_quote="Deloitte Haskins & Sells LLP audits ABC Power Limited",
    )
    res_invalid = PostLLMGuard.validate_candidate(
        raw_candidate=invalid_cand,
        expected_chunk_id=chunk_id,
        chunk_text=chunk_text,
        chunk_page=1,
        run_id=run_id,
        supplied_chunk_ids={chunk_id},
    )
    assert res_invalid.is_valid is False
    assert "INVALID_RELATION_TYPE" in (res_invalid.rejection_reason or "")


def test_invented_chunk_id_rejection() -> None:
    """Acceptance Check E3: Invented/unsupplied evidence chunk ID is rejected."""
    chunk_text = "HDFC Bank Limited lends to ABC Solar Limited."
    chunk_id = str(uuid.uuid4())
    invented_chunk_id = str(uuid.uuid4())
    run_id = str(uuid.uuid4())

    cand = RawCandidateFact(
        subject="HDFC Bank Limited",
        relation_type="LENDS_TO",
        object="ABC Solar Limited",
        evidence_quote="HDFC Bank Limited lends to ABC Solar Limited",
    )
    res = PostLLMGuard.validate_candidate(
        raw_candidate=cand,
        expected_chunk_id=invented_chunk_id,
        chunk_text=chunk_text,
        chunk_page=2,
        run_id=run_id,
        supplied_chunk_ids={chunk_id},  # invented_chunk_id not in supplied set!
    )
    assert res.is_valid is False
    assert "UNKNOWN_CHUNK_ID" in (res.rejection_reason or "")


def test_chunk_prioritizer_ordering() -> None:
    """Acceptance Check 5: Shareholding, promoter, and subsidiary sections prioritized."""
    prioritizer = ChunkPrioritizer()
    c1 = Chunk(
        chunk_id=uuid.uuid4(),
        version_id=uuid.uuid4(),
        company_id=uuid.uuid4(),
        page_start=10,
        page_end=10,
        section_path="Financial Information > Shareholding Pattern",
        text="Promoter shareholding is 65%",
        token_count=10,
        index_version="v1",
    )
    c2 = Chunk(
        chunk_id=uuid.uuid4(),
        version_id=uuid.uuid4(),
        company_id=uuid.uuid4(),
        page_start=2,
        page_end=2,
        section_path="General Introduction",
        text="Welcome to the document.",
        token_count=10,
        index_version="v1",
    )
    c3 = Chunk(
        chunk_id=uuid.uuid4(),
        version_id=uuid.uuid4(),
        company_id=uuid.uuid4(),
        page_start=15,
        page_end=15,
        section_path="Our Subsidiaries and Promoters",
        text="Subsidiary companies list.",
        token_count=10,
        index_version="v1",
    )

    ordered = prioritizer.prioritize_chunks([c2, c1, c3])
    # c1 and c3 must come before c2
    assert ordered[0] in (c1, c3)
    assert ordered[1] in (c1, c3)
    assert ordered[2] == c2


@pytest.mark.asyncio
async def test_full_extraction_run_pipeline_caching_and_idempotency(
    test_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    """Acceptance Checks E1, E2, E3, E4, E5, E6: End-to-end pipeline execution with mock LLM."""
    async with test_session_factory() as session:
        # 1. Create company, document, version, and chunks
        company = Company(
            company_id=str(uuid.uuid4()),
            canonical_name="Adani Green Energy Limited",
            cin="L67190MH2007PLC174823",
            sector="Renewable Energy",
        )
        session.add(company)
        await session.flush()

        doc = Document(
            document_id=str(uuid.uuid4()),
            company_id=company.company_id,
            filing_type=FilingType.DRHP,
            title="Draft Red Herring Prospectus",
            source_url="https://sebi.gov.in/filings/drhp.pdf",
        )
        session.add(doc)
        await session.flush()

        version = DocumentVersion(
            version_id=str(uuid.uuid4()),
            document_id=doc.document_id,
            sha256="aabbccddeeff11223344556677889900aabbccddeeff11223344556677889900",
            version_label="v1",
            storage_ref="storage/test.pdf",
            byte_size=1024,
            status=DocumentVersionStatus.PARSED,
        )
        session.add(version)
        await session.flush()

        chunk_text_1 = (
            "Adani Green Energy Limited holds 100% equity stake in Adani Solar Energy Limited. "
            "State Bank of India lends to Adani Green Energy Limited "
            "with total facility of Rs. 500 crore."
        )
        chunk_text_2 = (
            "Deloitte Haskins & Sells LLP audits Adani Green Energy Limited "
            "as statutory auditor for FY2024."
        )

        c1 = Chunk(
            chunk_id=str(uuid.uuid4()),
            version_id=version.version_id,
            company_id=company.company_id,
            page_start=12,
            page_end=12,
            section_path="Our Subsidiaries and Borrowings",
            chunk_type=ChunkType.TEXT,
            text=chunk_text_1,
            token_count=len(chunk_text_1.split()),
            source_block_ids=[],
            index_version="v1",
        )
        c2 = Chunk(
            chunk_id=str(uuid.uuid4()),
            version_id=version.version_id,
            company_id=company.company_id,
            page_start=18,
            page_end=18,
            section_path="Statutory Auditors",
            chunk_type=ChunkType.TEXT,
            text=chunk_text_2,
            token_count=len(chunk_text_2.split()),
            source_block_ids=[],
            index_version="v1",
        )
        session.add_all([c1, c2])
        await session.commit()

        # Mock LLM handler that returns 2 valid candidates and 1 adversarial candidate
        def mock_llm(text: str, section: str, page: int, cid: str) -> dict[str, Any]:
            if "Deloitte" in text:
                return {
                    "candidates": [
                        {
                            "subject": "Deloitte Haskins & Sells LLP",
                            "relation_type": "AUDITS",
                            "object": "Adani Green Energy Limited",
                            "value": None,
                            "unit": None,
                            "period": "FY2024",
                            "basis": None,
                            "evidence_quote": (
                                "Deloitte Haskins & Sells LLP audits Adani Green Energy Limited "
                                "as statutory auditor for FY2024."
                            ),
                        }
                    ]
                }
            return {
                "candidates": [
                    {
                        "subject": "Adani Green Energy Limited",
                        "relation_type": "OWNS",
                        "object": "Adani Solar Energy Limited",
                        "value": "100",
                        "unit": "%",
                        "period": None,
                        "basis": None,
                        "evidence_quote": (
                            "Adani Green Energy Limited holds 100% equity stake in "
                            "Adani Solar Energy Limited."
                        ),
                    },
                    {
                        # Adversarial candidate with hallucinated quote
                        "subject": "Adani Green Energy Limited",
                        "relation_type": "OWNS",
                        "object": "Imaginary Power Limited",
                        "value": "50",
                        "unit": "%",
                        "period": None,
                        "basis": None,
                        "evidence_quote": "Adani Green owns half of Imaginary Power",
                    },
                ]
            }

        llm_service = GeminiExtractionService(mock_handler=mock_llm)
        service = ExtractionService(session=session, llm_service=llm_service)

        # 2. Test Dry Run mode first (Acceptance Check E5)
        dry_run_req = ExtractRequest(dry_run=True, model_id="gemini-1.5-flash")
        dry_run_resp = await service.dry_run_extraction(version.version_id, dry_run_req)
        assert dry_run_resp.dry_run is True
        assert dry_run_resp.total_chunks == 2
        assert dry_run_resp.selected_chunks_count == 2
        assert dry_run_resp.estimated_input_tokens > 0
        assert len(dry_run_resp.sample_chunks) == 2

        # 3. Test Full Execution (Run 1)
        run_req = ExtractRequest(dry_run=False, model_id="gemini-1.5-flash")
        run_1 = await service.run_extraction(version.version_id, run_req)

        assert run_1.status.value == "COMPLETED"
        assert run_1.chunks_processed == 2
        assert run_1.candidates_count == 2  # 2 valid candidates passed guard
        assert run_1.rejected_count == 1  # 1 adversarial candidate rejected
        assert run_1.cost_tokens > 0

        # Assert Acceptance Check E2: 100% of stored candidate quotes are verbatim substrings
        stmt_facts = select(CandidateFact).where(CandidateFact.run_id == run_1.run_id)
        facts = list((await session.execute(stmt_facts)).scalars().all())
        assert len(facts) == 2

        for f in facts:
            # Check E6: No candidate has status other than CANDIDATE/REJECTED
            assert f.status == CandidateStatus.CANDIDATE
            # Check verbatim quote invariant against corresponding chunk
            target_chunk = c1 if f.evidence_chunk_id == c1.chunk_id else c2
            assert f.evidence_quote in target_chunk.text

        # Assert Acceptance Check E3: Hallucinated item recorded in rejected_candidate
        stmt_rej = select(RejectedCandidate).where(RejectedCandidate.run_id == run_1.run_id)
        rejected = list((await session.execute(stmt_rej)).scalars().all())
        assert len(rejected) == 1
        assert rejected[0].reason == "QUOTE_NOT_SUBSTRING"
        assert rejected[0].raw_candidate_json["object"] == "Imaginary Power Limited"

        # 4. Acceptance Check E4: Caching and Idempotency
        # Re-running extraction with identical config should read from LLMCache and cost 0 tokens
        run_2 = await service.run_extraction(version.version_id, run_req)
        assert run_2.status.value == "COMPLETED"
        assert run_2.candidates_count == 2
        assert run_2.cost_tokens == 0  # Re-run was completely cached and free!


@pytest.mark.asyncio
async def test_extraction_api_endpoints(
    test_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    """Acceptance Check 7: POST /v1/filings/{version_id}/extract
    and GET /v1/extraction-runs/{run_id}.
    """
    async with test_session_factory() as session:
        # Create minimal document version and chunk
        comp = Company(
            company_id=str(uuid.uuid4()),
            canonical_name="Sun Pharma Limited",
            cin="L24230GJ1993PLC019050",
            sector="Healthcare",
        )
        session.add(comp)
        await session.flush()

        doc = Document(
            document_id=str(uuid.uuid4()),
            company_id=comp.company_id,
            filing_type=FilingType.RHP,
            title="Red Herring Prospectus",
            source_url="https://bseindia.com/filings/rhp.pdf",
        )
        session.add(doc)
        await session.flush()

        ver = DocumentVersion(
            version_id=str(uuid.uuid4()),
            document_id=doc.document_id,
            sha256="11223344556677889900aabbccddeeff11223344556677889900aabbccddeeff",
            version_label="v1",
            storage_ref="storage/sun.pdf",
            byte_size=2048,
            status=DocumentVersionStatus.PARSED,
        )
        session.add(ver)
        await session.flush()

        chunk = Chunk(
            chunk_id=str(uuid.uuid4()),
            version_id=ver.version_id,
            company_id=comp.company_id,
            page_start=5,
            page_end=5,
            section_path="Our Promoters",
            chunk_type=ChunkType.TEXT,
            text="Dilip Shanghvi is the Promoter of Sun Pharma Limited.",
            token_count=10,
            source_block_ids=[],
            index_version="v1",
        )
        session.add(chunk)

        await session.commit()

        # Execute extraction to have a real run_id
        def mock_llm_single(text: str, section: str, page: int, cid: str) -> dict[str, Any]:
            return {
                "candidates": [
                    {
                        "subject": "Dilip Shanghvi",
                        "relation_type": "PROMOTER_OF",
                        "object": "Sun Pharma Limited",
                        "evidence_quote": "Dilip Shanghvi is the Promoter of Sun Pharma Limited.",
                    }
                ]
            }

        llm_service = GeminiExtractionService(mock_handler=mock_llm_single)
        svc = ExtractionService(session, llm_service=llm_service)
        real_run = await svc.run_extraction(ver.version_id, ExtractRequest(dry_run=False))

    async def override_get_db_session():
        async with test_session_factory() as s:
            yield s

    app.dependency_overrides[get_db_session] = override_get_db_session
    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test", headers=admin_auth_headers()) as ac:
            # 1. Test POST /v1/filings/{version_id}/extract (dry run mode)
            dry_resp = await ac.post(
                f"/v1/filings/{ver.version_id}/extract",
                json={"dry_run": True, "model_id": "gemini-1.5-flash"},
            )
            assert dry_resp.status_code == 200
            dry_json = dry_resp.json()
            assert dry_json["status"] == "ok"
            assert dry_json["data"]["dry_run"] is True
            assert dry_json["data"]["total_chunks"] == 1

            # 2. Test GET /v1/extraction-runs/{run_id}
            run_resp = await ac.get(f"/v1/extraction-runs/{real_run.run_id}")
            assert run_resp.status_code == 200
            run_json = run_resp.json()
            assert run_json["status"] == "ok"
            assert run_json["data"]["run_id"] == str(real_run.run_id)
            assert run_json["data"]["candidates_count"] == 1
            assert len(run_json["data"]["candidates"]) == 1
            cand = run_json["data"]["candidates"][0]
            assert cand["subject_mention"] == "Dilip Shanghvi"
            assert cand["relation_type"] == "PROMOTER_OF"
            assert cand["object_mention"] == "Sun Pharma Limited"
            assert cand["status"] == "CANDIDATE"

            # 3. Test GET non-existent run_id
            missing_resp = await ac.get(f"/v1/extraction-runs/{uuid.uuid4()}")
            assert missing_resp.status_code == 404
            missing_json = missing_resp.json()
            assert missing_json["status"] == "error"
            assert missing_json["data"]["error_code"] == "RUN_NOT_FOUND"

    finally:
        app.dependency_overrides.clear()
