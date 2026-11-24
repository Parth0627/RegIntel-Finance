"""Tests for M1.5: Entity Resolution (Exact ID, Approved Alias, Fuzzy Suggestions, Type Guard)."""

import uuid
from decimal import Decimal

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models.entities import (
    AliasStatus,
    EntityStatus,
    EntityType,
    ResolutionMethod,
    ResolutionStatus,
)
from app.models.extraction import CandidateFact, CandidateStatus, ClosedRelationType
from app.models.filings import Company, Document, DocumentVersion, FilingType
from app.models.indexing import Chunk, ChunkType
from app.models.parsing import Page
from app.repositories.entity_repository import EntityRepository
from app.services.m1_extraction.entity_resolver import EntityResolutionService
from app.services.m1_extraction.normalizer import normalize_mention
from app.services.m1_extraction.type_guard import validate_relation_entity_types


def test_normalizer_indian_variants_and_honorifics() -> None:
    """Tests normalization across common Indian corporate and person surface forms."""
    # 1. Corporate suffixes
    n1 = normalize_mention("Waaree Energies Limited")
    n2 = normalize_mention("Waaree Energies Ltd.")
    n3 = normalize_mention("Waaree Energies Ltd")
    assert n1.normalized_text == "waaree energies ltd"
    assert n2.normalized_text == "waaree energies ltd"
    assert n3.normalized_text == "waaree energies ltd"
    assert n1.entity_type_hint == EntityType.COMPANY

    # 2. Private Limited variants
    n_pvt1 = normalize_mention("Acme Solar Private Limited")
    n_pvt2 = normalize_mention("Acme Solar Pvt. Ltd.")
    n_pvt3 = normalize_mention("Acme Solar Pvt Ltd")
    assert n_pvt1.normalized_text == "acme solar pvt ltd"
    assert n_pvt2.normalized_text == "acme solar pvt ltd"
    assert n_pvt3.normalized_text == "acme solar pvt ltd"

    # 3. Ampersand standardization
    n_amp1 = normalize_mention("Larsen & Toubro Limited")
    n_amp2 = normalize_mention("Larsen and Toubro Ltd.")
    assert n_amp1.normalized_text == "larsen and toubro ltd"
    assert n_amp2.normalized_text == "larsen and toubro ltd"

    # 4. Person honorifics
    n_mr = normalize_mention("Mr. Hitesh Chimanlal Doshi")
    n_shri = normalize_mention("Shri Hitesh Chimanlal Doshi")
    assert n_mr.is_person_candidate is True
    assert n_mr.detected_honorific == "Mr."
    assert n_mr.normalized_text == "hitesh chimanlal doshi"
    assert n_shri.is_person_candidate is True
    assert n_shri.normalized_text == "hitesh chimanlal doshi"
    assert n_mr.entity_type_hint == EntityType.PERSON

    # 5. CIN and ISIN preservation
    n_cin = normalize_mention("U29299MH1990PLC059468")
    assert n_cin.normalized_text == "U29299MH1990PLC059468"
    assert n_cin.entity_type_hint == EntityType.COMPANY

    n_isin = normalize_mention("INE739V01019")
    assert n_isin.normalized_text == "INE739V01019"
    assert n_isin.entity_type_hint == EntityType.COMPANY


def test_type_guard_blocks_illegal_corporate_pairings() -> None:
    """Asserts domain constraints on PERSON and COMPANY relation pairings."""
    # 1. PERSON cannot be object of SUBSIDIARY_OF
    valid, reason = validate_relation_entity_types(
        subject_type=EntityType.COMPANY,
        relation_type="SUBSIDIARY_OF",
        object_type=EntityType.PERSON,
    )
    assert valid is False
    assert "PERSON cannot be the object of SUBSIDIARY_OF" in str(reason)

    # 2. PERSON cannot be subject of SUBSIDIARY_OF
    valid, reason = validate_relation_entity_types(
        subject_type=EntityType.PERSON,
        relation_type="SUBSIDIARY_OF",
        object_type=EntityType.COMPANY,
    )
    assert valid is False
    assert "PERSON cannot be the subject of SUBSIDIARY_OF" in str(reason)

    # 3. COMPANY cannot be PROMOTER_OF a PERSON
    valid, reason = validate_relation_entity_types(
        subject_type=EntityType.COMPANY,
        relation_type="PROMOTER_OF",
        object_type=EntityType.PERSON,
    )
    assert valid is False
    assert "COMPANY cannot be PROMOTER_OF a PERSON" in str(reason)

    # 4. Valid pairings must pass
    valid, reason = validate_relation_entity_types(
        subject_type=EntityType.PERSON,
        relation_type="PROMOTER_OF",
        object_type=EntityType.COMPANY,
    )
    assert valid is True
    assert reason is None

    valid, reason = validate_relation_entity_types(
        subject_type=EntityType.COMPANY,
        relation_type="SUBSIDIARY_OF",
        object_type=EntityType.COMPANY,
    )
    assert valid is True
    assert reason is None


@pytest.mark.asyncio
async def test_strict_resolution_order_and_no_fuzzy_auto_merge(
    test_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    """Verifies: Exact ID -> Approved Alias -> Fuzzy (NEEDS_REVIEW) -> New Entity.

    Critical Invariant: NEVER auto-merge on fuzzy score alone!
    """
    async with test_session_factory() as session:
        repo = EntityRepository(session)
        service = EntityResolutionService(repo, fuzzy_threshold=60.0)

        # Seed pilot entities
        seeded = await repo.seed_pilot_entities()
        waaree_ent = next(e for e in seeded if e.canonical_name == "Waaree Energies Limited")

        # 1. Exact CIN auto-resolves
        d_cin = await service.resolve_single_mention("U29299MH1990PLC059468")
        assert d_cin.status == ResolutionStatus.AUTO_RESOLVED
        assert d_cin.method == ResolutionMethod.EXACT_ID
        assert d_cin.candidate_entity_id == waaree_ent.entity_id

        # 2. Exact ISIN auto-resolves
        d_isin = await service.resolve_single_mention("INE739V01019")
        assert d_isin.status == ResolutionStatus.AUTO_RESOLVED
        assert d_isin.method == ResolutionMethod.EXACT_ID
        assert d_isin.candidate_entity_id == waaree_ent.entity_id

        # 3. Approved alias auto-resolves
        d_alias = await service.resolve_single_mention("Waaree Energies Ltd.")
        assert d_alias.status == ResolutionStatus.AUTO_RESOLVED
        assert d_alias.method == ResolutionMethod.APPROVED_ALIAS
        assert d_alias.candidate_entity_id == waaree_ent.entity_id

        # 4. Fuzzy match: "Waaree Energy Systems" is similar to "Waaree Energies"
        # MUST generate suggestions and mark NEEDS_REVIEW; NEVER AUTO_RESOLVED!
        d_fuzzy = await service.resolve_single_mention("Waaree Energy Systems Limited")
        assert d_fuzzy.status == ResolutionStatus.NEEDS_REVIEW
        assert d_fuzzy.method == ResolutionMethod.FUZZY_SUGGESTION
        assert d_fuzzy.candidate_entity_id == waaree_ent.entity_id
        assert d_fuzzy.score is not None and d_fuzzy.score >= 60.0
        assert d_fuzzy.details is not None and "suggestions" in d_fuzzy.details

        # 5. Distinct entities with similar names must NOT merge:
        # "Waaree Renewable Technologies Limited" is a distinct company, not Waaree Energies!
        d_distinct = await service.resolve_single_mention("Waaree Renewable Technologies Limited")
        assert d_distinct.status == ResolutionStatus.NEEDS_REVIEW
        # It is flagged for human review, never silently merged with Waaree Energies
        assert d_distinct.status != ResolutionStatus.AUTO_RESOLVED

        # 6. Novel entity with no match -> creates PENDING entity with NEEDS_REVIEW
        d_new = await service.resolve_single_mention("SunBright Silicon Private Limited")
        assert d_new.status == ResolutionStatus.NEEDS_REVIEW
        assert d_new.method == ResolutionMethod.NEW_ENTITY
        assert d_new.candidate_entity_id is not None

        # Verify the newly created entity is in PENDING status
        new_ent = await repo.get_entity_by_id(d_new.candidate_entity_id)
        assert new_ent is not None
        assert new_ent.status == EntityStatus.PENDING
        assert new_ent.canonical_name == "SunBright Silicon Private Limited"


@pytest.mark.asyncio
async def test_alias_approval_flips_future_resolution(
    test_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    """Asserts that approving a pending alias immediately causes resolutions to AUTO_RESOLVE."""
    async with test_session_factory() as session:
        repo = EntityRepository(session)
        service = EntityResolutionService(repo)
        await repo.seed_pilot_entities()

        # Step 1: Query an unapproved alias
        mention = "Waaree Solar PV"
        d1 = await service.resolve_single_mention(mention)
        assert d1.status == ResolutionStatus.NEEDS_REVIEW

        # Step 2: Add this alias as PENDING to Waaree Energies
        waaree = await repo.get_entity_by_cin("U29299MH1990PLC059468")
        assert waaree is not None
        alias = await repo.add_alias(
            entity_id=waaree.entity_id,
            alias_text=mention,
            status=AliasStatus.PENDING,
        )

        # Still unresolved while PENDING
        d2 = await service.resolve_single_mention(mention)
        assert d2.status == ResolutionStatus.NEEDS_REVIEW

        # Step 3: Approve the alias (human reviewer action)
        approved_alias = await repo.approve_alias(alias.alias_id)
        assert approved_alias is not None
        assert approved_alias.status == AliasStatus.APPROVED

        # Step 4: Same mention now AUTO_RESOLVES without needing re-extraction!
        d3 = await service.resolve_single_mention(mention)
        assert d3.status == ResolutionStatus.AUTO_RESOLVED
        assert d3.method == ResolutionMethod.APPROVED_ALIAS
        assert d3.candidate_entity_id == waaree.entity_id


@pytest.mark.asyncio
async def test_resolve_candidate_facts_with_type_guard_and_provenance(
    test_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    """Verifies batch fact resolution, filling IDs while preserving original mentions."""
    async with test_session_factory() as session:
        repo = EntityRepository(session)
        service = EntityResolutionService(repo)
        await repo.seed_pilot_entities()

        # Create dummy document version and chunk
        comp = Company(
            company_id=str(uuid.uuid4()),
            canonical_name="Premier Energies Limited",
            cin="U40106TG1995PLC019749",
            sector="Solar",
        )
        doc = Document(
            document_id=str(uuid.uuid4()),
            company_id=comp.company_id,
            filing_type=FilingType.DRHP,
            title="DRHP",
            source_url="https://example.com/premier_drhp.pdf",
        )
        version = DocumentVersion(
            version_id=str(uuid.uuid4()),
            document_id=doc.document_id,
            sha256="aabbcc112233",
            storage_ref="/mock/drhp.pdf",
            byte_size=1024,
        )
        page = Page(
            page_id=str(uuid.uuid4()),
            version_id=version.version_id,
            page_number=1,
            width=595.0,
            height=842.0,
        )
        chunk = Chunk(
            chunk_id=str(uuid.uuid4()),
            version_id=version.version_id,
            company_id=comp.company_id,
            page_start=1,
            page_end=1,
            section_path="Board",
            chunk_type=ChunkType.TEXT,
            text="Premier Energies Limited holds 100% in Premier Solar Private Limited.",
            token_count=12,
            source_block_ids=[],
            index_version="v1",
        )
        session.add_all([comp, doc, version, page, chunk])
        await session.flush()

        # Seed an approved subsidiary entity for test
        premier_sub = await repo.create_entity(
            canonical_name="Premier Solar Private Limited",
            entity_type=EntityType.COMPANY,
            status=EntityStatus.APPROVED,
        )
        await repo.add_alias(
            entity_id=premier_sub.entity_id,
            alias_text="Premier Solar Private Limited",
            status=AliasStatus.APPROVED,
        )

        # 1. Fact 1: Valid company-to-company SUBSIDIARY_OF
        fact1 = CandidateFact(
            candidate_id=str(uuid.uuid4()),
            run_id=str(uuid.uuid4()),
            subject_mention="Premier Solar Private Limited",
            relation_type=ClosedRelationType.SUBSIDIARY_OF,
            object_mention="Premier Energies Limited",
            value_numeric=Decimal("100.00"),
            unit="%",
            evidence_chunk_id=chunk.chunk_id,
            evidence_page=1,
            evidence_quote="Premier Energies Limited holds 100% in Premier Solar Private Limited.",
            confidence=0.95,
            status=CandidateStatus.CANDIDATE,
        )

        # 2. Fact 2: Invalid type pairing: Person as object of SUBSIDIARY_OF
        # Create a person entity
        person_ent = await repo.create_entity(
            canonical_name="Mr. Chiranjeev Saluja",
            entity_type=EntityType.PERSON,
            status=EntityStatus.APPROVED,
        )
        await repo.add_alias(
            entity_id=person_ent.entity_id,
            alias_text="Mr. Chiranjeev Saluja",
            status=AliasStatus.APPROVED,
        )

        fact2_invalid = CandidateFact(
            candidate_id=str(uuid.uuid4()),
            run_id=fact1.run_id,
            subject_mention="Premier Solar Private Limited",
            relation_type=ClosedRelationType.SUBSIDIARY_OF,
            object_mention="Mr. Chiranjeev Saluja",  # PERSON CANNOT BE PARENT IN SUBSIDIARY_OF!
            value_numeric=None,
            unit=None,
            evidence_chunk_id=chunk.chunk_id,
            evidence_page=1,
            evidence_quote="Invalid relation candidate quote",
            confidence=0.50,
            status=CandidateStatus.CANDIDATE,
        )
        session.add_all([fact1, fact2_invalid])
        await session.flush()

        # Resolve candidate facts
        stats = await service.resolve_candidate_facts([fact1, fact2_invalid])

        # Assert Fact 1: auto-resolved and IDs populated
        assert fact1.subject_entity_id == premier_sub.entity_id
        assert fact1.object_entity_id is not None
        # Original verbatim mention MUST BE PRESERVED
        assert fact1.subject_mention == "Premier Solar Private Limited"
        assert fact1.object_mention == "Premier Energies Limited"

        # Assert Fact 2: blocked by Type Guard! Entity ID is not assigned
        assert stats["type_guard_blocked"] == 1
        assert fact2_invalid.object_entity_id is None
        # Original mention preserved
        assert fact2_invalid.object_mention == "Mr. Chiranjeev Saluja"


@pytest.mark.asyncio
async def test_entity_merge_and_reversible_audit(
    test_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    """Asserts entity merge moves aliases, updates facts, and maintains full audit trail."""
    async with test_session_factory() as session:
        repo = EntityRepository(session)

        # Create target entity
        target = await repo.create_entity(
            canonical_name="Vikram Solar Limited",
            cin="U18100WB2005PLC106557",
            status=EntityStatus.APPROVED,
        )

        # Create duplicate source entity
        source = await repo.create_entity(
            canonical_name="Vikram Solar Pvt Ltd",
            status=EntityStatus.PENDING,
        )
        alias1 = await repo.add_alias(
            entity_id=source.entity_id,
            alias_text="Vikram Solar Pvt Ltd",
            status=AliasStatus.PENDING,
        )
        alias2 = await repo.add_alias(
            entity_id=source.entity_id,
            alias_text="Vikram Solar Power",
            status=AliasStatus.PENDING,
        )

        # Perform merge
        audit = await repo.merge_entities(
            source_entity_id=source.entity_id,
            target_entity_id=target.entity_id,
            decided_by="human:test_auditor",
        )

        assert audit.source_entity_id == source.entity_id
        assert audit.target_entity_id == target.entity_id
        assert set(audit.moved_alias_ids) == {alias1.alias_id, alias2.alias_id}

        # Check source is now REJECTED/merged
        source_refreshed = await repo.get_entity_by_id(source.entity_id)
        assert source_refreshed is not None
        assert source_refreshed.status == EntityStatus.REJECTED

        # Check target now owns the moved aliases
        target_refreshed = await repo.get_entity_by_id(target.entity_id)
        assert target_refreshed is not None
        target_alias_ids = {a.alias_id for a in target_refreshed.aliases}
        assert alias1.alias_id in target_alias_ids
        assert alias2.alias_id in target_alias_ids


@pytest.mark.asyncio
async def test_entity_resolution_api_endpoints(
    async_client: AsyncClient,
    test_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    """Tests POST /v1/entities/resolve, GET /v1/entities/{id}, and GET /v1/entity-aliases."""
    # 1. Batch resolution endpoint
    payload = {
        "mentions": [
            "Waaree Energies Limited",
            "U40106TG1995PLC019749",
            "Waaree Renewable Technologies Limited",
            "Some Brand New Solar Startup LLP",
        ]
    }
    resp = await async_client.post("/v1/entities/resolve", json=payload)
    assert resp.status_code == 200
    data = resp.json()["data"]

    assert data["total_count"] == 4
    # Waaree Energies and CIN auto-resolve
    assert data["auto_resolved_count"] >= 2
    assert data["needs_review_count"] >= 1

    decisions = data["decisions"]
    # Check Waaree Energies Limited
    d_waaree = next(d for d in decisions if d["mention_text"] == "Waaree Energies Limited")
    assert d_waaree["status"] == "AUTO_RESOLVED"
    assert d_waaree["candidate_entity_id"] is not None
    waaree_id = d_waaree["candidate_entity_id"]

    # 2. GET /v1/entities/{id}
    ent_resp = await async_client.get(f"/v1/entities/{waaree_id}")
    assert ent_resp.status_code == 200
    ent_data = ent_resp.json()["data"]
    assert ent_data["canonical_name"] == "Waaree Energies Limited"
    assert ent_data["cin"] == "U29299MH1990PLC059468"
    assert len(ent_data["aliases"]) >= 1

    # 3. GET /v1/entity-aliases?status=PENDING
    aliases_resp = await async_client.get("/v1/entity-aliases?status=PENDING")
    assert aliases_resp.status_code == 200
    alias_items = aliases_resp.json()["data"]
    assert isinstance(alias_items, list)
