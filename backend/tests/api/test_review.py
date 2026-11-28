from decimal import Decimal

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.entities import EntityStatus, EntityType
from app.models.extraction import ClosedRelationType
from app.models.filings import Company, Document, DocumentVersion, DocumentVersionStatus, FilingType
from app.models.review import ReviewAction, ReviewItem, ReviewItemType, ReviewStatus
from app.models.validation import Fact, FactStatus
from app.repositories.entity_repository import EntityRepository
from app.repositories.review_repository import ReviewRepository
from app.repositories.validation_repository import ValidationRepository
from app.schemas.review import EditedFactFields, ReviewDecisionRequest
from app.core.config import get_settings
from app.services.m1_review.review_service import ReviewService
from tests.conftest import admin_auth_headers, user_auth_headers


@pytest.fixture
async def sample_review_setup(test_db_session: AsyncSession):
    """Creates a sample company, version, entities, evidence, and review items."""
    company = Company(
        company_id="co-rev-01",
        canonical_name="Waaree Energies Limited",
        cin="L40100MH1990PLC058700",
        isin="INE012345678",
        sector="Renewable Energy",
    )
    test_db_session.add(company)

    doc = Document(
        document_id="doc-rev-01",
        company_id=company.company_id,
        filing_type=FilingType.DRHP,
        title="Draft Red Herring Prospectus",
        source_url="https://sebi.gov.in/drhp/waaree.pdf",
    )
    test_db_session.add(doc)

    version = DocumentVersion(
        version_id="ver-rev-01",
        document_id=doc.document_id,
        sha256="abcde12345rev01010101010101010101010101010101010101010101010101",
        version_label="v1",
        storage_ref="ab/cd/rev.pdf",
        byte_size=1024,
        status=DocumentVersionStatus.PARSED,
    )
    test_db_session.add(version)

    # Entities
    entity_repo = EntityRepository(test_db_session)
    parent_ent = await entity_repo.create_entity(
        canonical_name="Waaree Energies Limited",
        entity_type=EntityType.COMPANY,
        status=EntityStatus.APPROVED,
    )
    sub_ent = await entity_repo.create_entity(
        canonical_name="Waaree Solar Private Limited",
        entity_type=EntityType.COMPANY,
        status=EntityStatus.APPROVED,
    )
    person_ent = await entity_repo.create_entity(
        canonical_name="Hitesh Doshi",
        entity_type=EntityType.PERSON,
        status=EntityStatus.APPROVED,
    )

    # Fact with evidence (NEEDS_REVIEW)
    val_repo = ValidationRepository(test_db_session)
    fact, evidence = await val_repo.create_fact_with_evidence(
        subject_entity_id=sub_ent.entity_id,
        relation_type=ClosedRelationType.SUBSIDIARY_OF.value,
        object_entity_id=parent_ent.entity_id,
        value_numeric=Decimal("100.00"),
        unit="%",
        period="FY2024",
        basis="Consolidated",
        status=FactStatus.NEEDS_REVIEW,
        version_id=version.version_id,
        page=42,
        bbox=[50.0, 100.0, 450.0, 120.0],
        quote=(
            "Waaree Solar Private Limited is a wholly owned subsidiary of Waaree Energies Limited."
        ),
        section_path="Corporate Structure > Subsidiaries",
    )

    # Review item
    review_repo = ReviewRepository(test_db_session)
    review_item = await review_repo.create_review_item(
        item_type=ReviewItemType.FACT,
        reason_codes=["VALIDATION_NEEDS_REVIEW"],
        priority=2,
        fact_id=fact.fact_id,
        company_id=company.company_id,
        version_id=version.version_id,
    )

    await test_db_session.commit()
    return {
        "company": company,
        "version": version,
        "parent_ent": parent_ent,
        "sub_ent": sub_ent,
        "person_ent": person_ent,
        "fact": fact,
        "evidence": evidence,
        "review_item": review_item,
    }


@pytest.mark.asyncio
async def test_human_accept_creates_accepted_fact_and_atomic_outbox(
    test_db_session: AsyncSession,
    sample_review_setup: dict,
):
    """H1 & H2: Human ACCEPT validates invariants and creates outbox event atomically."""
    item: ReviewItem = sample_review_setup["review_item"]
    fact: Fact = sample_review_setup["fact"]

    service = ReviewService(test_db_session)
    res = await service.submit_decision(
        review_id=item.review_id,
        request=ReviewDecisionRequest(
            action=ReviewAction.ACCEPT,
            editor="lead_auditor@regintel.com",
            expected_version=1,
            note="Verified against page 42 table 4.",
        ),
    )
    await test_db_session.commit()

    assert res.action == ReviewAction.ACCEPT
    assert res.item_status == ReviewStatus.RESOLVED
    assert res.fact_status == FactStatus.ACCEPTED.value
    assert res.new_version == 2

    # Invalidate session cache and reload fact and outbox
    val_repo = ValidationRepository(test_db_session)
    reloaded_fact = await val_repo.get_fact_by_id(fact.fact_id)
    assert reloaded_fact.status == FactStatus.ACCEPTED
    assert len(reloaded_fact.evidence_items) == 1

    # Outbox event
    outbox_events = await val_repo.get_pending_outbox_events()
    assert len(outbox_events) == 1
    assert outbox_events[0].event_type == "FACT_ACCEPTED"
    assert outbox_events[0].payload["accepted_via"] == "HUMAN_REVIEW"

    # Database invariant check
    unlinked = await val_repo.get_accepted_facts_without_evidence_count()
    assert unlinked == 0


@pytest.mark.asyncio
async def test_human_reject_leaves_no_accepted_record(
    test_db_session: AsyncSession,
    sample_review_setup: dict,
):
    """H2: Human REJECT marks fact REJECTED and creates no outbox event."""
    item: ReviewItem = sample_review_setup["review_item"]
    fact: Fact = sample_review_setup["fact"]

    service = ReviewService(test_db_session)
    res = await service.submit_decision(
        review_id=item.review_id,
        request=ReviewDecisionRequest(
            action=ReviewAction.REJECT,
            editor="reviewer@regintel.com",
            expected_version=1,
            note="Spurious entity match.",
        ),
    )
    await test_db_session.commit()

    assert res.action == ReviewAction.REJECT
    assert res.fact_status == FactStatus.REJECTED.value

    val_repo = ValidationRepository(test_db_session)
    reloaded_fact = await val_repo.get_fact_by_id(fact.fact_id)
    assert reloaded_fact.status == FactStatus.REJECTED

    # No outbox event for rejection
    outbox_events = await val_repo.get_pending_outbox_events()
    assert len(outbox_events) == 0


@pytest.mark.asyncio
async def test_edit_and_accept_updates_fields_and_reruns_checks(
    test_db_session: AsyncSession,
    sample_review_setup: dict,
):
    """H1: Human EDIT_AND_ACCEPT updates candidate fields, stores audit diff, and accepts."""
    item: ReviewItem = sample_review_setup["review_item"]
    fact: Fact = sample_review_setup["fact"]

    service = ReviewService(test_db_session)
    res = await service.submit_decision(
        review_id=item.review_id,
        request=ReviewDecisionRequest(
            action=ReviewAction.EDIT_AND_ACCEPT,
            editor="senior_analyst@regintel.com",
            expected_version=1,
            note="Corrected equity percent from 100 to 51.",
            edited_fields=EditedFactFields(
                value_numeric=Decimal("51.00"),
                basis="Restated Standalone",
            ),
        ),
    )
    await test_db_session.commit()

    assert res.action == ReviewAction.EDIT_AND_ACCEPT
    assert res.fact_status == FactStatus.ACCEPTED.value

    val_repo = ValidationRepository(test_db_session)
    reloaded_fact = await val_repo.get_fact_by_id(fact.fact_id)
    assert reloaded_fact.value_numeric == Decimal("51.00")
    assert reloaded_fact.basis == "Restated Standalone"


@pytest.mark.asyncio
async def test_optimistic_locking_and_stale_version_conflict(
    test_db_session: AsyncSession,
    sample_review_setup: dict,
):
    """H4: Stale expected_version causes 409 Conflict error and blocks concurrent overwrite."""
    item: ReviewItem = sample_review_setup["review_item"]
    service = ReviewService(test_db_session)

    # First reviewer succeeds
    await service.submit_decision(
        review_id=item.review_id,
        request=ReviewDecisionRequest(
            action=ReviewAction.REJECT,
            editor="reviewer_1@regintel.com",
            expected_version=1,
        ),
    )
    await test_db_session.commit()

    # Second reviewer attempts to submit against stale version 1
    from app.core.errors import ConflictError

    with pytest.raises(ConflictError) as exc_info:
        await service.submit_decision(
            review_id=item.review_id,
            request=ReviewDecisionRequest(
                action=ReviewAction.ACCEPT,
                editor="reviewer_2@regintel.com",
                expected_version=1,  # Stale version
            ),
        )
    err_msg = str(exc_info.value).lower()
    assert "already been resolved" in err_msg or "conflict" in err_msg


@pytest.mark.asyncio
async def test_human_cannot_accept_evidence_less_fact(
    test_db_session: AsyncSession,
    sample_review_setup: dict,
):
    """H5: Invariant check prevents human from accepting an evidence-less fact."""
    from app.core.errors import ValidationError

    # Create an evidence-less fact
    fact_no_ev = Fact(
        fact_id="fact-no-ev-999",
        relation_type=ClosedRelationType.SUBSIDIARY_OF.value,
        version_id=sample_review_setup["version"].version_id,
        fact_key="dummy_no_ev_fact_key",
        status=FactStatus.NEEDS_REVIEW,
    )
    test_db_session.add(fact_no_ev)
    await test_db_session.flush()

    review_repo = ReviewRepository(test_db_session)
    item_no_ev = await review_repo.create_review_item(
        item_type=ReviewItemType.FACT,
        reason_codes=["NO_EVIDENCE"],
        priority=1,
        fact_id=fact_no_ev.fact_id,
    )
    await test_db_session.commit()

    service = ReviewService(test_db_session)
    with pytest.raises(ValidationError) as exc_info:
        await service.submit_decision(
            review_id=item_no_ev.review_id,
            request=ReviewDecisionRequest(
                action=ReviewAction.ACCEPT,
                editor="admin@regintel.com",
                expected_version=1,
            ),
        )
    assert "evidence-less" in str(exc_info.value).lower()


@pytest.mark.asyncio
async def test_type_constraint_violation_blocked_on_accept(
    test_db_session: AsyncSession,
    sample_review_setup: dict,
):
    """Hard check: Human cannot accept a fact violating domain ontology (PERSON as subsidiary)."""
    from app.core.errors import ValidationError

    parent_co = sample_review_setup["parent_ent"]
    person = sample_review_setup["person_ent"]

    val_repo = ValidationRepository(test_db_session)
    illegal_fact, _ = await val_repo.create_fact_with_evidence(
        subject_entity_id=person.entity_id,  # PERSON as subsidiary!
        relation_type=ClosedRelationType.SUBSIDIARY_OF.value,
        object_entity_id=parent_co.entity_id,
        status=FactStatus.NEEDS_REVIEW,
        version_id=sample_review_setup["version"].version_id,
        page=10,
        quote="Hitesh Doshi is a subsidiary of Waaree Energies Limited.",
    )

    review_repo = ReviewRepository(test_db_session)
    item = await review_repo.create_review_item(
        item_type=ReviewItemType.FACT,
        reason_codes=["TYPE_CONSTRAINT_VIOLATION"],
        fact_id=illegal_fact.fact_id,
    )
    await test_db_session.commit()

    service = ReviewService(test_db_session)
    with pytest.raises(ValidationError) as exc:
        await service.submit_decision(
            review_id=item.review_id,
            request=ReviewDecisionRequest(
                action=ReviewAction.ACCEPT,
                editor="admin@regintel.com",
                expected_version=1,
            ),
        )
    assert "type constraint" in str(exc.value).lower()


@pytest.mark.asyncio
async def test_merge_entity_updates_dependent_candidate_and_audit(
    test_db_session: AsyncSession,
    sample_review_setup: dict,
):
    """H3: MERGE_ENTITY action updates fact references to target entity and writes audit."""
    entity_repo = EntityRepository(test_db_session)
    target = await entity_repo.create_entity(
        canonical_name="Waaree Solar Global Private Limited",
        entity_type=EntityType.COMPANY,
        status=EntityStatus.APPROVED,
    )

    item = sample_review_setup["review_item"]
    service = ReviewService(test_db_session)
    res = await service.submit_decision(
        review_id=item.review_id,
        request=ReviewDecisionRequest(
            action=ReviewAction.MERGE_ENTITY,
            editor="data_admin@regintel.com",
            expected_version=1,
            source_entity_id=sample_review_setup["sub_ent"].entity_id,
            target_entity_id=target.entity_id,
            note="Merging duplicate subsidiary into canonical global entity.",
        ),
    )
    await test_db_session.commit()

    assert res.action == ReviewAction.MERGE_ENTITY
    val_repo = ValidationRepository(test_db_session)
    reloaded_fact = await val_repo.get_fact_by_id(sample_review_setup["fact"].fact_id)
    assert reloaded_fact.subject_entity_id == target.entity_id


@pytest.mark.asyncio
async def test_review_api_endpoints(
    async_client: AsyncClient,
    sample_review_setup: dict,
):
    """Verifies GET /v1/review/items and GET /v1/review/items/{id} REST API responses."""
    item: ReviewItem = sample_review_setup["review_item"]

    # 0. The review queue is admin-only
    assert (await async_client.get("/v1/review/items", headers={"Authorization": ""})).status_code == 401
    assert (await async_client.get("/v1/review/items", headers=user_auth_headers("customer-1"))).status_code == 403
    headers = admin_auth_headers()

    # 1. List queue items
    res = await async_client.get("/v1/review/items", headers=headers)
    assert res.status_code == 200
    envelope = res.json()
    assert envelope["status"] == "ok"
    assert envelope["data"]["total"] >= 1
    assert len(envelope["data"]["items"]) >= 1

    # 2. Get item detail
    detail_res = await async_client.get(f"/v1/review/items/{item.review_id}", headers=headers)
    assert detail_res.status_code == 200
    detail_env = detail_res.json()
    assert detail_env["status"] == "ok"
    data = detail_env["data"]
    assert data["item"]["review_id"] == item.review_id
    assert data["fact"]["relation_type"] == ClosedRelationType.SUBSIDIARY_OF.value
    assert "wholly owned subsidiary" in data["fact"]["evidence_quote"]
