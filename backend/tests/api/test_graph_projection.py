"""Comprehensive test suite for M1.9 Neo4j Graph Projection (Acceptance Checks J1-J6)."""

import uuid

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.session import get_db_session
from app.main import app
from app.models.entities import Entity, EntityStatus, EntityType
from app.models.filings import Company, Document, DocumentVersion, DocumentVersionStatus, FilingType
from app.models.validation import (
    Evidence,
    Fact,
    FactEvidence,
    FactStatus,
    OutboxEvent,
    OutboxStatus,
)
from app.services.m1_graph.graph_service import GraphService
from app.services.m1_graph.graph_store import InMemoryGraphStore, set_graph_store
from app.services.m1_graph.outbox_worker import OutboxWorker


@pytest.fixture(autouse=True)
def setup_in_memory_graph():
    """Ensure a fresh in-memory graph store for every test."""
    store = InMemoryGraphStore()
    set_graph_store(store)
    yield store
    set_graph_store(None)


async def seed_pilot_test_data(session: AsyncSession) -> dict[str, str]:
    """Helper seeding 2 pilot companies with accepted relational facts and evidence."""
    # 1. Pilot Companies
    waaree_co = Company(
        company_id=str(uuid.uuid4()),
        canonical_name="Waaree Energies Limited",
        cin="U29299MH1990PLC059468",
        isin="INE739V01019",
        sector="Solar Energy",
    )
    premier_co = Company(
        company_id=str(uuid.uuid4()),
        canonical_name="Premier Energies Limited",
        cin="U40106TG1995PLC019749",
        isin="INE248U01012",
        sector="Solar Energy",
    )
    session.add_all([waaree_co, premier_co])
    await session.flush()

    # 2. Canonical Entities
    waaree_ent = Entity(
        entity_id=str(uuid.uuid4()),
        canonical_name="Waaree Energies Limited",
        entity_type=EntityType.COMPANY,
        cin="U29299MH1990PLC059468",
        isin="INE739V01019",
        status=EntityStatus.APPROVED,
    )
    hitesh_ent = Entity(
        entity_id=str(uuid.uuid4()),
        canonical_name="Hitesh Chimanlal Doshi",
        entity_type=EntityType.PERSON,
        status=EntityStatus.APPROVED,
    )
    solar_am_ent = Entity(
        entity_id=str(uuid.uuid4()),
        canonical_name="Waaree Solar Americas Inc.",
        entity_type=EntityType.COMPANY,
        status=EntityStatus.APPROVED,
    )
    deloitte_ent = Entity(
        entity_id=str(uuid.uuid4()),
        canonical_name="Deloitte Haskins & Sells",
        entity_type=EntityType.ORG,
        status=EntityStatus.APPROVED,
    )

    premier_ent = Entity(
        entity_id=str(uuid.uuid4()),
        canonical_name="Premier Energies Limited",
        entity_type=EntityType.COMPANY,
        cin="U40106TG1995PLC019749",
        isin="INE248U01012",
        status=EntityStatus.APPROVED,
    )
    saluja_ent = Entity(
        entity_id=str(uuid.uuid4()),
        canonical_name="Surender Pal Singh Saluja",
        entity_type=EntityType.PERSON,
        status=EntityStatus.APPROVED,
    )
    pv_ent = Entity(
        entity_id=str(uuid.uuid4()),
        canonical_name="Premier Energies Photovoltaic Private Limited",
        entity_type=EntityType.COMPANY,
        status=EntityStatus.APPROVED,
    )
    session.add_all(
        [
            waaree_ent,
            hitesh_ent,
            solar_am_ent,
            deloitte_ent,
            premier_ent,
            saluja_ent,
            pv_ent,
        ]
    )
    await session.flush()

    # 3. Document and Version
    doc = Document(
        document_id=str(uuid.uuid4()),
        company_id=waaree_co.company_id,
        title="DRHP Waaree Energies",
        filing_type=FilingType.DRHP,
        source_url="https://example.com/waaree.pdf",
    )
    session.add(doc)
    await session.flush()

    version = DocumentVersion(
        version_id=str(uuid.uuid4()),
        document_id=doc.document_id,
        sha256="waaree_sha256_mock_hash",
        byte_size=1024 * 1024,
        page_count=200,
        version_label="v1.0",
        storage_ref="filings/waaree.pdf",
        status=DocumentVersionStatus.PARSED,
    )
    session.add(version)
    await session.flush()

    # 4. Evidence items
    ev1 = Evidence(
        evidence_id=str(uuid.uuid4()),
        version_id=version.version_id,
        page=120,
        bbox={"x0": 50, "y0": 100, "x1": 400, "y1": 130},
        quote="Hitesh Chimanlal Doshi is the Promoter of Waaree Energies Limited.",
    )
    ev2 = Evidence(
        evidence_id=str(uuid.uuid4()),
        version_id=version.version_id,
        page=145,
        bbox={"x0": 50, "y0": 200, "x1": 400, "y1": 230},
        quote="Waaree Solar Americas Inc. is a wholly-owned subsidiary of Waaree Energies Limited.",
    )
    ev3 = Evidence(
        evidence_id=str(uuid.uuid4()),
        version_id=version.version_id,
        page=62,
        bbox={"x0": 50, "y0": 300, "x1": 400, "y1": 330},
        quote="Deloitte Haskins & Sells serves as Statutory Auditor of Waaree Energies Limited.",
    )
    ev4 = Evidence(
        evidence_id=str(uuid.uuid4()),
        version_id=version.version_id,
        page=110,
        bbox={"x0": 50, "y0": 100, "x1": 400, "y1": 130},
        quote="Surender Pal Singh Saluja is the Promoter of Premier Energies Limited.",
    )
    ev5 = Evidence(
        evidence_id=str(uuid.uuid4()),
        version_id=version.version_id,
        page=135,
        bbox={"x0": 50, "y0": 200, "x1": 400, "y1": 230},
        quote=(
            "Premier Energies Photovoltaic Private Limited is an operating subsidiary "
            "of Premier Energies Limited."
        ),
    )
    session.add_all([ev1, ev2, ev3, ev4, ev5])
    await session.flush()

    # 5. Relational Facts
    fact1 = Fact(
        fact_id=str(uuid.uuid4()),
        subject_entity_id=hitesh_ent.entity_id,
        relation_type="PROMOTER_OF",
        object_entity_id=waaree_ent.entity_id,
        fact_key=f"{hitesh_ent.entity_id}:PROMOTER_OF:{waaree_ent.entity_id}",
        period="FY2024",
        basis="consolidated",
        status=FactStatus.ACCEPTED,
        version_id=version.version_id,
    )
    fact2 = Fact(
        fact_id=str(uuid.uuid4()),
        subject_entity_id=solar_am_ent.entity_id,
        relation_type="SUBSIDIARY_OF",
        object_entity_id=waaree_ent.entity_id,
        fact_key=f"{solar_am_ent.entity_id}:SUBSIDIARY_OF:{waaree_ent.entity_id}",
        period="FY2024",
        basis="consolidated",
        status=FactStatus.ACCEPTED,
        version_id=version.version_id,
    )
    fact3 = Fact(
        fact_id=str(uuid.uuid4()),
        subject_entity_id=deloitte_ent.entity_id,
        relation_type="AUDITS",
        object_entity_id=waaree_ent.entity_id,
        fact_key=f"{deloitte_ent.entity_id}:AUDITS:{waaree_ent.entity_id}",
        period="FY2024",
        basis="standalone",
        status=FactStatus.ACCEPTED,
        version_id=version.version_id,
    )
    fact4 = Fact(
        fact_id=str(uuid.uuid4()),
        subject_entity_id=saluja_ent.entity_id,
        relation_type="PROMOTER_OF",
        object_entity_id=premier_ent.entity_id,
        fact_key=f"{saluja_ent.entity_id}:PROMOTER_OF:{premier_ent.entity_id}",
        period="FY2024",
        basis="consolidated",
        status=FactStatus.ACCEPTED,
        version_id=version.version_id,
    )
    fact5 = Fact(
        fact_id=str(uuid.uuid4()),
        subject_entity_id=pv_ent.entity_id,
        relation_type="SUBSIDIARY_OF",
        object_entity_id=premier_ent.entity_id,
        fact_key=f"{pv_ent.entity_id}:SUBSIDIARY_OF:{premier_ent.entity_id}",
        period="FY2024",
        basis="consolidated",
        status=FactStatus.ACCEPTED,
        version_id=version.version_id,
    )
    session.add_all([fact1, fact2, fact3, fact4, fact5])
    await session.flush()

    # FactEvidence Links
    fe1 = FactEvidence(fact_id=fact1.fact_id, evidence_id=ev1.evidence_id)
    fe2 = FactEvidence(fact_id=fact2.fact_id, evidence_id=ev2.evidence_id)
    fe3 = FactEvidence(fact_id=fact3.fact_id, evidence_id=ev3.evidence_id)
    fe4 = FactEvidence(fact_id=fact4.fact_id, evidence_id=ev4.evidence_id)
    fe5 = FactEvidence(fact_id=fact5.fact_id, evidence_id=ev5.evidence_id)
    session.add_all([fe1, fe2, fe3, fe4, fe5])

    # Outbox events
    for f in [fact1, fact2, fact3, fact4, fact5]:
        outbox = OutboxEvent(
            event_id=str(uuid.uuid4()),
            event_type="FACT_ACCEPTED",
            payload={"fact_id": f.fact_id},
            status=OutboxStatus.PENDING,
        )
        session.add(outbox)

    await session.commit()

    return {
        "waaree_company_id": waaree_co.company_id,
        "waaree_entity_id": waaree_ent.entity_id,
        "hitesh_entity_id": hitesh_ent.entity_id,
        "solar_am_entity_id": solar_am_ent.entity_id,
        "deloitte_entity_id": deloitte_ent.entity_id,
        "premier_company_id": premier_co.company_id,
        "premier_entity_id": premier_ent.entity_id,
        "fact1_id": fact1.fact_id,
        "fact2_id": fact2.fact_id,
        "fact3_id": fact3.fact_id,
        "fact4_id": fact4.fact_id,
        "fact5_id": fact5.fact_id,
    }


@pytest.mark.asyncio
async def test_acceptance_j1_incremental_projection_and_edge_count(
    test_session_factory: async_sessionmaker[AsyncSession],
    setup_in_memory_graph: InMemoryGraphStore,
):
    """J1: Accepted facts appear as nodes/edges; edge count equals SQL accepted relations."""
    async with test_session_factory() as session:
        await seed_pilot_test_data(session)

        # Count accepted relation facts in SQL
        stmt = select(Fact).where(
            Fact.status == FactStatus.ACCEPTED,
            Fact.subject_entity_id.isnot(None),
            Fact.object_entity_id.isnot(None),
        )
        sql_facts = (await session.execute(stmt)).scalars().all()
        assert len(sql_facts) == 5

        # Process outbox events incrementally
        worker = OutboxWorker(setup_in_memory_graph)
        processed = await worker.run_pending(session)
        assert processed == 5

        node_count, edge_count = await setup_in_memory_graph.get_counts()
        assert edge_count == len(sql_facts) == 5
        assert node_count == 7


@pytest.mark.asyncio
async def test_acceptance_j2_rebuild_from_scratch_equals_incremental(
    test_session_factory: async_sessionmaker[AsyncSession],
    setup_in_memory_graph: InMemoryGraphStore,
):
    """J2: Full rebuild produces identical node and edge counts to incremental processing."""
    async with test_session_factory() as session:
        await seed_pilot_test_data(session)

        # 1. Run incremental worker
        worker = OutboxWorker(setup_in_memory_graph)
        await worker.run_pending(session)
        inc_nodes, inc_edges = await setup_in_memory_graph.get_counts()

        # 2. Run rebuild from scratch
        service = GraphService(setup_in_memory_graph)
        reb_nodes, reb_edges = await service.rebuild_from_sql(session)

        assert reb_nodes == inc_nodes
        assert reb_edges == inc_edges


@pytest.mark.asyncio
async def test_acceptance_j3_one_hop_and_two_hop_queries_with_evidence(
    test_session_factory: async_sessionmaker[AsyncSession],
    setup_in_memory_graph: InMemoryGraphStore,
):
    """J3: 1-hop and 2-hop queries return sensible neighborhoods with evidence IDs on every edge."""
    async with test_session_factory() as session:
        ids = await seed_pilot_test_data(session)
        worker = OutboxWorker(setup_in_memory_graph)
        await worker.run_pending(session)

        async def override_get_db():
            yield session

        app.dependency_overrides[get_db_session] = override_get_db
        try:
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                # 1-hop query for Waaree
                w_id = ids["waaree_company_id"]
                resp_1hop = await client.get(f"/v1/companies/{w_id}/graph?hops=1")
                assert resp_1hop.status_code == 200
                env_1 = resp_1hop.json()
                assert env_1["status"] == "ok"
                data_1 = env_1["data"]
                assert data_1["node_count"] == 4  # Waaree, Hitesh Doshi, Solar Americas, Deloitte
                assert data_1["edge_count"] == 3
                assert len(env_1["evidence_ids"]) == 3

                for edge in data_1["edges"]:
                    assert len(edge["data"]["evidence_ids"]) > 0

                # 2-hop query from Hitesh Doshi entity
                h_id = ids["hitesh_entity_id"]
                resp_2hop = await client.get(f"/v1/companies/{h_id}/graph?hops=2")
                assert resp_2hop.status_code == 200
                env_2 = resp_2hop.json()
                data_2 = env_2["data"]
                # Reaches Hitesh -> Waaree -> (Solar Americas, Deloitte)
                assert data_2["node_count"] == 4
                assert data_2["edge_count"] == 3
        finally:
            app.dependency_overrides.pop(get_db_session, None)


@pytest.mark.asyncio
async def test_acceptance_j4_revoking_fact_removes_edge_after_outbox(
    test_session_factory: async_sessionmaker[AsyncSession],
    setup_in_memory_graph: InMemoryGraphStore,
):
    """J4: Revoking a fact in SQL removes the edge after the outbox worker runs."""
    async with test_session_factory() as session:
        ids = await seed_pilot_test_data(session)
        worker = OutboxWorker(setup_in_memory_graph)
        await worker.run_pending(session)

        # Initial edge count is 5
        _, edge_count = await setup_in_memory_graph.get_counts()
        assert edge_count == 5

        # Emit revocation outbox event
        rev_ev = OutboxEvent(
            event_id=str(uuid.uuid4()),
            event_type="FACT_REVOKED",
            payload={"fact_id": ids["fact3_id"]},  # Deloitte AUDITS Waaree
            status=OutboxStatus.PENDING,
        )
        session.add(rev_ev)
        await session.commit()

        # Run outbox worker
        await worker.run_pending(session)

        # Edge count should drop to 4
        _, new_edge_count = await setup_in_memory_graph.get_counts()
        assert new_edge_count == 4

        # Verify Deloitte AUDITS Waaree edge is gone
        service = GraphService(setup_in_memory_graph)
        resp, _, _, _ = await service.get_subgraph(session, ids["waaree_company_id"], hops=1)
        edge_ids = [e.data.id for e in resp.edges]
        assert ids["fact3_id"] not in edge_ids


@pytest.mark.asyncio
async def test_acceptance_j5_stale_state_signalling_on_lag(
    test_session_factory: async_sessionmaker[AsyncSession],
    setup_in_memory_graph: InMemoryGraphStore,
):
    """J5: Stale-state signalling works when the projection lags behind SQL facts."""
    async with test_session_factory() as session:
        ids = await seed_pilot_test_data(session)
        worker = OutboxWorker(setup_in_memory_graph)
        await worker.run_pending(session)

        # Create a pending unapplied event simulating lag
        pending_ev = OutboxEvent(
            event_id=str(uuid.uuid4()),
            event_type="FACT_ACCEPTED",
            payload={"fact_id": str(uuid.uuid4())},
            status=OutboxStatus.PENDING,
        )
        session.add(pending_ev)
        await session.commit()

        async def override_get_db():
            yield session

        app.dependency_overrides[get_db_session] = override_get_db
        try:
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                res = await client.get(f"/v1/companies/{ids['waaree_company_id']}/graph")
                assert res.status_code == 200
                body = res.json()
                assert body["status"] == "stale"
                assert any(w["code"] == "GRAPH_PROJECTION_LAGGING" for w in body["warnings"])

                # Catch up by processing pending event
                await worker.run_pending(session)

                # Query again, status should be ok
                res_ok = await client.get(f"/v1/companies/{ids['waaree_company_id']}/graph")
                assert res_ok.status_code == 200
                body_ok = res_ok.json()
                assert body_ok["status"] == "ok"
        finally:
            app.dependency_overrides.pop(get_db_session, None)


@pytest.mark.asyncio
async def test_graph_relation_filtering_and_truncation_cap(
    test_session_factory: async_sessionmaker[AsyncSession],
    setup_in_memory_graph: InMemoryGraphStore,
):
    """Verifies relations parameter filtering and cap/truncation behavior."""
    async with test_session_factory() as session:
        ids = await seed_pilot_test_data(session)
        worker = OutboxWorker(setup_in_memory_graph)
        await worker.run_pending(session)

        async def override_get_db():
            yield session

        app.dependency_overrides[get_db_session] = override_get_db
        try:
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                # Filter by PROMOTER_OF
                res_filter = await client.get(
                    f"/v1/companies/{ids['waaree_company_id']}/graph?relations=PROMOTER_OF"
                )
                assert res_filter.status_code == 200
                data_f = res_filter.json()["data"]
                assert data_f["edge_count"] == 1
                assert data_f["edges"][0]["data"]["relation_type"] == "PROMOTER_OF"

                # Truncation with limit=1
                res_trunc = await client.get(
                    f"/v1/companies/{ids['waaree_company_id']}/graph?limit=1"
                )
                assert res_trunc.status_code == 200
                data_t = res_trunc.json()["data"]
                assert data_t["truncated"] is True
                assert data_t["edge_count"] <= 1
        finally:
            app.dependency_overrides.pop(get_db_session, None)


@pytest.mark.asyncio
async def test_dead_letter_table_on_permanent_failure(
    test_session_factory: async_sessionmaker[AsyncSession],
):
    """Verifies that an event failing MAX_RETRIES times moves to outbox_dead_letter."""
    async with test_session_factory() as session:
        # Create an event with an invalid payload that causes an error in handler
        bad_event = OutboxEvent(
            event_id=str(uuid.uuid4()),
            event_type="FACT_ACCEPTED",
            payload={"fact_id": "non_existent_id"},
            status=OutboxStatus.PENDING,
            retry_count=2,  # Already failed twice
        )
        session.add(bad_event)
        await session.commit()

        # Mock graph_store to throw an exception
        class FaultyStore(InMemoryGraphStore):
            async def upsert_relationship(self, *args, **kwargs):
                raise RuntimeError("Simulated transient Neo4j connection failure")

        worker = OutboxWorker(FaultyStore())

        # Manually force failure in process_event
        from unittest.mock import patch

        with patch.object(
            worker,
            "_handle_fact_accepted",
            side_effect=RuntimeError("Simulated permanent DB failure"),
        ):
            ok = await worker.process_event(session, bad_event)
            assert ok is False

        await session.commit()

        # Check event status and dead letter queue
        assert bad_event.status == OutboxStatus.FAILED
        assert bad_event.retry_count == 3
        assert "Simulated permanent DB failure" in (bad_event.last_error or "")

        from app.models.graph import OutboxDeadLetter

        dl_stmt = select(OutboxDeadLetter).where(OutboxDeadLetter.event_id == bad_event.event_id)
        dl_res = await session.execute(dl_stmt)
        dead_letter = dl_res.scalar_one_or_none()
        assert dead_letter is not None
        assert dead_letter.retry_count == 3
        assert "Simulated permanent DB failure" in dead_letter.error_message


@pytest.mark.asyncio
async def test_rebuild_graph_script_execution(
    test_session_factory: async_sessionmaker[AsyncSession],
    setup_in_memory_graph: InMemoryGraphStore,
):
    """Verifies the python -m app.scripts.rebuild_graph entrypoint."""
    from unittest.mock import patch

    from app.scripts.rebuild_graph import main

    async with test_session_factory() as session:
        await seed_pilot_test_data(session)

        with patch("app.scripts.rebuild_graph.async_session_factory", return_value=session):
            code = await main()
            assert code == 0

        node_count, edge_count = await setup_in_memory_graph.get_counts()
        assert node_count == 7
        assert edge_count == 5
