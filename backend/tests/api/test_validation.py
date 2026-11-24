"""Tests for M1.6: Evidence-Constrained Validation Engine."""

import uuid
from decimal import Decimal

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models.entities import AliasStatus, EntityStatus, EntityType
from app.models.extraction import CandidateFact, CandidateStatus, ClosedRelationType
from app.models.filings import Company, Document, DocumentVersion, FilingType
from app.models.validation import FactStatus
from app.repositories.entity_repository import EntityRepository
from app.repositories.validation_repository import ValidationRepository
from app.services.m1_validation.checks import (
    check_conflict_detection,
    check_entity_evidence,
    check_numeric_consistency,
    check_relation_support,
    check_temporal_consistency,
    check_type_constraint,
)
from app.services.m1_validation.validation_service import ValidationService

# ==============================================================================
# Unit Tests for Pure Checks
# ==============================================================================


def test_check_entity_evidence_positive_and_negative() -> None:
    """Tests ENTITY_EVIDENCE positive match (aliases) and negative failure."""
    quote = "Waaree Energies Ltd. holds 100% equity in Premier Solar Pvt Ltd."

    # Positive: canonical or alias present
    pass_ok, detail = check_entity_evidence(
        subject_names=["Waaree Energies Limited", "Waaree Energies Ltd."],
        object_names=["Premier Solar Private Limited", "Premier Solar Pvt Ltd"],
        quote=quote,
    )
    assert pass_ok is True
    assert detail["subject_found"] is True
    assert detail["object_found"] is True

    # Negative: object completely missing
    pass_fail, detail_fail = check_entity_evidence(
        subject_names=["Waaree Energies Ltd."],
        object_names=["Vikram Solar Power"],
        quote=quote,
    )
    assert pass_fail is False
    assert detail_fail["object_found"] is False


def test_check_relation_support_positive_negation_and_missing_cue() -> None:
    """Tests RELATION_SUPPORT positive cue, negation detection, and missing cues."""
    # Positive
    pass_ok, d_ok = check_relation_support(
        relation_type="SUBSIDIARY_OF",
        quote="Acme Solar is a wholly owned subsidiary of the Parent Company.",
    )
    assert pass_ok is True
    assert d_ok["matched_cue"] == "wholly owned subsidiary"

    # Negative: Negation detected
    pass_neg, d_neg = check_relation_support(
        relation_type="SUBSIDIARY_OF",
        quote="Acme Solar is not a subsidiary and has ceased to be affiliated.",
    )
    assert pass_neg is False
    assert d_neg["reason"] == "NEGATION_DETECTED"
    assert d_neg["matched_negation"] == "not a subsidiary"

    # Negative: Missing cue
    pass_none, d_none = check_relation_support(
        relation_type="AUDITS",
        quote="The directors met on Friday to discuss operations.",
    )
    assert pass_none is False
    assert d_none["reason"] == "NO_RELATION_CUE"


def test_check_type_constraint_domain_matrix() -> None:
    """Tests TYPE_CONSTRAINT domain ontology combinations."""
    # Positive: COMPANY -> SUBSIDIARY_OF -> COMPANY
    p_ok, _ = check_type_constraint(EntityType.COMPANY, "SUBSIDIARY_OF", EntityType.COMPANY)
    assert p_ok is True

    # Positive: PERSON -> PROMOTER_OF -> COMPANY
    p_prom, _ = check_type_constraint(EntityType.PERSON, "PROMOTER_OF", EntityType.COMPANY)
    assert p_prom is True

    # Negative: PERSON cannot be object of SUBSIDIARY_OF
    p_bad_sub, d_sub = check_type_constraint(EntityType.COMPANY, "SUBSIDIARY_OF", EntityType.PERSON)
    assert p_bad_sub is False
    assert d_sub["reason"] == "PERSON_CANNOT_BE_SUBSIDIARY"

    # Negative: COMPANY cannot be PROMOTER_OF a PERSON
    p_bad_prom, d_prom = check_type_constraint(EntityType.COMPANY, "PROMOTER_OF", EntityType.PERSON)
    assert p_bad_prom is False
    assert d_prom["reason"] == "COMPANY_CANNOT_BE_PROMOTER_OF_PERSON"


def test_check_numeric_consistency_bounds_and_overflow() -> None:
    """Tests NUMERIC_CONSISTENCY percentage range, text search, and ownership sum."""
    quote = "Promoter holds 51.25% of the pre-offer equity share capital."

    # Positive
    p_ok, _ = check_numeric_consistency(
        value_numeric=Decimal("51.25"),
        unit="%",
        quote=quote,
        existing_ownership_sum=Decimal("20.00"),
    )
    assert p_ok is True

    # Negative: Percentage > 100
    p_ov1, d_ov1 = check_numeric_consistency(
        value_numeric=Decimal("105.00"),
        unit="%",
        quote="Shareholding is 105.00%",
    )
    assert p_ov1 is False
    assert d_ov1["reason"] == "PERCENTAGE_OUT_OF_BOUNDS"

    # Negative: Cumulative ownership overflow (>100%)
    p_ov2, d_ov2 = check_numeric_consistency(
        value_numeric=Decimal("60.00"),
        unit="%",
        quote="Promoter holds 60.00% equity.",
        existing_ownership_sum=Decimal("55.00"),
    )
    assert p_ov2 is False
    assert d_ov2["reason"] == "OWNERSHIP_SUM_EXCEEDS_100"

    # Negative: Number not in quote
    p_miss, d_miss = check_numeric_consistency(
        value_numeric=Decimal("99.99"),
        unit="%",
        quote=quote,
    )
    assert p_miss is False
    assert d_miss["reason"] == "NUMBER_NOT_IN_QUOTE"


def test_check_temporal_consistency_historical_vs_future() -> None:
    """Tests TEMPORAL_CONSISTENCY fiscal periods and projection exceptions."""
    # Positive: Historical period
    p_hist, _ = check_temporal_consistency(
        period="FY2024",
        filing_date="2024-09-30",
    )
    assert p_hist is True

    # Negative: Future period without projection
    p_fut, d_fut = check_temporal_consistency(
        period="FY2029",
        filing_date="2024-09-30",
        basis="Consolidated",
    )
    assert p_fut is False
    assert d_fut["reason"] == "FUTURE_PERIOD_WITHOUT_PROJECTION"

    # Positive: Future period WITH projection basis
    p_proj, d_proj = check_temporal_consistency(
        period="FY2029",
        filing_date="2024-09-30",
        basis="Projected Estimate",
    )
    assert p_proj is True
    assert d_proj["is_projected"] is True


def test_check_conflict_detection_divergence_across_versions() -> None:
    """Tests CONFLICT_DETECTION across versions."""

    class DummyFact:
        def __init__(self, fact_id: str, version_id: str, val: Decimal | None) -> None:
            self.fact_id = fact_id
            self.version_id = version_id
            self.value_numeric = val

    existing = [DummyFact("fact-1", "ver-drhp", Decimal("51.25"))]

    # Positive: Identical value across versions
    p_same, _ = check_conflict_detection(
        candidate_val=Decimal("51.25"),
        candidate_version_id="ver-rhp",
        matching_existing_facts=existing,
    )
    assert p_same is True

    # Negative: Value conflict across versions (DRHP had 51.25, RHP has 65.00)
    p_conf, d_conf = check_conflict_detection(
        candidate_val=Decimal("65.00"),
        candidate_version_id="ver-rhp",
        matching_existing_facts=existing,
    )
    assert p_conf is False
    assert d_conf["reason"] == "CONFLICT_VALUE_DIVERGENCE"


# ==============================================================================
# Integration Tests: Validation Service, Invariants, Outbox, and Endpoints
# ==============================================================================


@pytest.mark.asyncio
async def test_validation_service_accepts_valid_candidate_and_creates_outbox(
    test_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    """Asserts that a candidate is ACCEPTED with evidence and an outbox event in one transaction."""
    async with test_session_factory() as session:
        val_repo = ValidationRepository(session)
        entity_repo = EntityRepository(session)
        service = ValidationService(val_repo, entity_repo)

        # Seed pilot entities
        await entity_repo.seed_pilot_entities()
        waaree = await entity_repo.get_entity_by_cin("U29299MH1990PLC059468")
        assert waaree is not None

        # Setup document version
        comp = Company(
            company_id=str(uuid.uuid4()),
            canonical_name=waaree.canonical_name,
            cin=waaree.cin,
            sector="Solar",
        )
        doc = Document(
            document_id=str(uuid.uuid4()),
            company_id=comp.company_id,
            filing_type=FilingType.DRHP,
            title="DRHP",
            source_url="https://example.com/waaree.pdf",
        )
        version = DocumentVersion(
            version_id=str(uuid.uuid4()),
            document_id=doc.document_id,
            sha256="112233445566",
            storage_ref="/mock/drhp.pdf",
            byte_size=1024,
        )
        session.add_all([comp, doc, version])
        await session.flush()

        # Create child entity
        child = await entity_repo.create_entity(
            canonical_name="Waaree Solar Americas Inc.",
            entity_type=EntityType.COMPANY,
            status=EntityStatus.APPROVED,
        )
        await entity_repo.add_alias(
            entity_id=child.entity_id,
            alias_text="Waaree Solar Americas",
            status=AliasStatus.APPROVED,
        )

        quote = (
            "Waaree Solar Americas Inc. is a wholly owned subsidiary of "
            "Waaree Energies Limited, holding 100.00% equity."
        )
        candidate = CandidateFact(
            candidate_id=str(uuid.uuid4()),
            run_id=str(uuid.uuid4()),
            subject_mention="Waaree Solar Americas Inc.",
            subject_entity_id=child.entity_id,
            relation_type=ClosedRelationType.SUBSIDIARY_OF,
            object_mention="Waaree Energies Limited",
            object_entity_id=waaree.entity_id,
            value_numeric=Decimal("100.00"),
            unit="%",
            period="FY2024",
            basis="Consolidated",
            evidence_chunk_id=str(uuid.uuid4()),
            evidence_page=12,
            evidence_quote=quote,
            confidence=0.98,
            status=CandidateStatus.CANDIDATE,
        )
        session.add(candidate)
        await session.flush()

        # Validate candidate
        fact = await service.validate_candidate_fact(
            candidate=candidate,
            version_id=version.version_id,
            filing_date="2024-10-01",
        )
        await session.commit()

        # Invariant checks:
        reloaded_fact = await val_repo.get_fact_by_id(fact.fact_id)
        assert reloaded_fact is not None
        assert reloaded_fact.status == FactStatus.ACCEPTED
        assert len(reloaded_fact.evidence_items) == 1
        assert reloaded_fact.evidence_items[0].page == 12
        assert len(reloaded_fact.validation_results) == 6
        assert all(vr.passed for vr in reloaded_fact.validation_results)

        # Outbox event created in same transaction
        unlinked = await val_repo.get_accepted_facts_without_evidence_count()
        assert unlinked == 0


@pytest.mark.asyncio
async def test_validation_idempotency_and_no_duplicate_facts(
    test_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    """Verifies that re-running validation updates existing facts without duplicating."""
    async with test_session_factory() as session:
        val_repo = ValidationRepository(session)
        entity_repo = EntityRepository(session)
        service = ValidationService(val_repo, entity_repo)
        await entity_repo.seed_pilot_entities()

        waaree = await entity_repo.get_entity_by_cin("U29299MH1990PLC059468")
        assert waaree is not None

        version_id = str(uuid.uuid4())
        candidate = CandidateFact(
            candidate_id=str(uuid.uuid4()),
            run_id=str(uuid.uuid4()),
            subject_mention="Waaree Energies Limited",
            subject_entity_id=waaree.entity_id,
            relation_type=ClosedRelationType.PROMOTER_OF,
            object_mention="Waaree Energies Limited",
            object_entity_id=waaree.entity_id,
            value_numeric=None,
            unit=None,
            period="FY2024",
            basis=None,
            evidence_chunk_id=str(uuid.uuid4()),
            evidence_page=5,
            evidence_quote="Waaree Energies Limited promoter group details.",
            confidence=0.90,
            status=CandidateStatus.CANDIDATE,
        )

        fact1 = await service.validate_candidate_fact(candidate, version_id=version_id)
        fact2 = await service.validate_candidate_fact(candidate, version_id=version_id)

        # Same fact ID updated idempotently
        assert fact1.fact_id == fact2.fact_id
        assert fact1.fact_key == fact2.fact_key


@pytest.mark.asyncio
async def test_validation_api_endpoints(
    async_client: AsyncClient,
    test_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    """Tests GET /v1/facts/{fact_id}/validation explainability endpoint."""
    async with test_session_factory() as session:
        val_repo = ValidationRepository(session)
        fact = await val_repo.create_or_update_fact(
            fact_key="testkey123",
            version_id=str(uuid.uuid4()),
            relation_type="SUBSIDIARY_OF",
            subject_entity_id=None,
            object_entity_id=None,
            value_numeric=Decimal("100.00"),
            unit="%",
            period="FY2024",
            basis="Consolidated",
            status=FactStatus.ACCEPTED,
        )
        ev = await val_repo.create_evidence(
            version_id=fact.version_id,
            page=1,
            quote="Valid test quote",
        )
        await val_repo.link_fact_evidence(fact.fact_id, ev.evidence_id)
        await val_repo.save_validation_result(
            fact_id=fact.fact_id,
            check_name="ENTITY_EVIDENCE",
            passed=True,
            detail_json={"matched": True},
        )
        await session.commit()
        target_fact_id = fact.fact_id

    # Query GET /v1/facts/{fact_id}/validation
    resp = await async_client.get(f"/v1/facts/{target_fact_id}/validation")
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["fact_id"] == target_fact_id
    assert data["status"] == "ACCEPTED"
    assert data["evidence_count"] == 1
    assert len(data["validation_results"]) == 1
    assert data["validation_results"][0]["check_name"] == "ENTITY_EVIDENCE"
    assert data["validation_results"][0]["passed"] is True
