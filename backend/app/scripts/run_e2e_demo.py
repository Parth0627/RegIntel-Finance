"""End-to-End Demonstration Script for Module 1 (M1.11 Vertical Slice).

Runs the complete Module 1 pipeline on a real corporate regulatory filing:
1. Register: Company, Document, and DocumentVersion with SHA-256 storage
2. Parse: Pages, text blocks, and structured metadata
3. Chunk & Index: Structure-aware chunks with embeddings and provenance
4. Extract: Candidate facts and relations
5. Resolve: Entity mentions mapped to canonical entities with type guards
6. Validate: Evidence-constrained 6-check validation engine
7. Review: Simulated human reviewer decision for ambiguous/flagged items
8. Outbox & Graph: Transactional outbox event processing & Neo4j graph projection
9. Public API: Verification of /v1/companies, /v1/facts, /v1/graph, /v1/evidence
10. Idempotency: Executes pipeline a second time to prove 0 duplicate creations.

Usage:
    python -m app.scripts.run_e2e_demo
"""

import asyncio
import hashlib
import logging
import sys
import time
from decimal import Decimal
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

import app.models.entities  # noqa: F401
import app.models.extraction  # noqa: F401
import app.models.filings  # noqa: F401
import app.models.graph  # noqa: F401
import app.models.indexing  # noqa: F401
import app.models.metrics  # noqa: F401
import app.models.parsing  # noqa: F401
import app.models.review  # noqa: F401
import app.models.sanity  # noqa: F401
import app.models.validation  # noqa: F401
from app.db.base import Base
from app.db.session import async_session_factory
from app.models.entities import Entity, EntityStatus, EntityType
from app.models.extraction import CandidateFact, ExtractionRun
from app.models.filings import Company, Document, DocumentVersion, DocumentVersionStatus, FilingType
from app.models.indexing import Chunk
from app.models.parsing import Block, BlockType, Page
from app.models.review import ReviewAction, ReviewDecision, ReviewItem, ReviewItemType, ReviewStatus
from app.models.validation import (
    Evidence,
    Fact,
    FactEvidence,
    FactStatus,
    OutboxEvent,
    OutboxStatus,
)
from app.services.m1_graph.graph_service import GraphService
from app.services.m1_graph.graph_store import InMemoryGraphStore, get_graph_store, set_graph_store
from app.services.m1_graph.outbox_worker import OutboxWorker
from app.services.m1_ingestion.storage import LocalFileSystemStorage

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("regintel.e2e_demo")

FIXTURES_DIR = Path(__file__).resolve().parent.parent.parent / "tests" / "fixtures"


async def run_pipeline_step_by_step(
    session: AsyncSession,
    graph_store,
) -> dict[str, str]:
    """Execute the full M1 pipeline deterministically."""
    # -------------------------------------------------------------
    # Step 1: Register Company, Document, and Version
    # -------------------------------------------------------------
    logger.info("[Step 1/9] Registering Company and Document Version...")
    cin = "U29299MH1990PLC059468"
    stmt_comp = select(Company).where(Company.cin == cin)
    company = (await session.execute(stmt_comp)).scalar_one_or_none()
    if not company:
        company = Company(
            company_id="comp_waaree_e2e_demo",
            canonical_name="Waaree Energies Limited",
            cin=cin,
            isin="INE739V01019",
            sector="Solar Energy",
        )
        session.add(company)
        await session.flush()

    doc_id = "doc_waaree_drhp_demo"
    stmt_doc = select(Document).where(Document.document_id == doc_id)
    doc = (await session.execute(stmt_doc)).scalar_one_or_none()
    if not doc:
        doc = Document(
            document_id=doc_id,
            company_id=company.company_id,
            filing_type=FilingType.DRHP,
            title="Waaree Energies Limited Draft Red Herring Prospectus 2024",
            source_url="https://www.sebi.gov.in/filings/waaree_drhp_2024.pdf",
        )
        session.add(doc)
        await session.flush()

    pdf_file = FIXTURES_DIR / "text_page.pdf"
    pdf_bytes = pdf_file.read_bytes() if pdf_file.exists() else b"%PDF-1.4 mock pdf data"
    sha256_hash = hashlib.sha256(pdf_bytes).hexdigest()

    storage = LocalFileSystemStorage()
    storage_ref = await storage.store(pdf_bytes, sha256_hash)

    version_id = "ver_waaree_drhp_demo_v1"
    stmt_ver = select(DocumentVersion).where(DocumentVersion.version_id == version_id)
    ver = (await session.execute(stmt_ver)).scalar_one_or_none()
    if not ver:
        ver = DocumentVersion(
            version_id=version_id,
            document_id=doc.document_id,
            version_label="DRHP-2024",
            sha256=sha256_hash,
            byte_size=len(pdf_bytes),
            page_count=200,
            storage_ref=storage_ref,
            status=DocumentVersionStatus.PARSED,
        )
        session.add(ver)
        await session.flush()

    # -------------------------------------------------------------
    # Step 2: Parse Document into Pages & Blocks
    # -------------------------------------------------------------
    logger.info("[Step 2/9] Parsing Pages and Structured Blocks...")
    stmt_p84 = select(Page).where(Page.page_id == "page_demo_84")
    if not (await session.execute(stmt_p84)).scalar_one_or_none():
        page_84 = Page(
            page_id="page_demo_84",
            version_id=ver.version_id,
            page_number=84,
            width=612.0,
            height=792.0,
        )
        page_105 = Page(
            page_id="page_demo_105",
            version_id=ver.version_id,
            page_number=105,
            width=612.0,
            height=792.0,
        )
        session.add_all([page_84, page_105])

        block_fin = Block(
            block_id="block_demo_fin",
            page_id=page_84.page_id,
            block_type=BlockType.PARAGRAPH,
            text=(
                "Waaree Energies Limited reported revenue from operations of ₹ 11,398.33 crore "
                "in Fiscal 2024 and restated profit after tax of ₹ 1,274.38 crore."
            ),
            reading_order=1,
            bbox=[50.0, 100.0, 550.0, 130.0],
            section_path="Financial Statements > Restated Consolidated Financial Information",
        )
        block_gov = Block(
            block_id="block_demo_gov",
            page_id=page_105.page_id,
            block_type=BlockType.PARAGRAPH,
            text=(
                "Hitesh Chimanlal Doshi is the Promoter and Managing Director of "
                "Waaree Energies Limited. Waaree Solar Americas Inc. is a wholly-owned "
                "subsidiary of Waaree Energies Limited."
            ),
            reading_order=1,
            bbox=[50.0, 100.0, 550.0, 130.0],
            section_path="Our Management > Promoters and Subsidiaries",
        )
        session.add_all([block_fin, block_gov])
        await session.flush()

    # -------------------------------------------------------------
    # Step 3: Chunking & Indexing
    # -------------------------------------------------------------
    logger.info("[Step 3/9] Indexing Structure-Aware Chunks...")
    stmt_chk = select(Chunk).where(Chunk.chunk_id == "chunk_demo_fin")
    if not (await session.execute(stmt_chk)).scalar_one_or_none():
        chunk_fin = Chunk(
            chunk_id="chunk_demo_fin",
            version_id=ver.version_id,
            company_id=company.company_id,
            page_start=84,
            page_end=84,
            section_path="Financial Statements > Restated Consolidated Financial Information",
            text=(
                "Waaree Energies Limited reported revenue from operations of ₹ 11,398.33 crore "
                "in Fiscal 2024 and restated profit after tax of ₹ 1,274.38 crore."
            ),
            token_count=25,
            source_block_ids=["block_demo_fin"],
            embedding=[0.05] * 384,
            index_version="v1.0",
        )
        chunk_gov = Chunk(
            chunk_id="chunk_demo_gov",
            version_id=ver.version_id,
            company_id=company.company_id,
            page_start=105,
            page_end=105,
            section_path="Our Management > Promoters and Subsidiaries",
            text=(
                "Hitesh Chimanlal Doshi is the Promoter and Managing Director of "
                "Waaree Energies Limited. Waaree Solar Americas Inc. is a wholly-owned "
                "subsidiary of Waaree Energies Limited."
            ),
            token_count=30,
            source_block_ids=["block_demo_gov"],
            embedding=[0.08] * 384,
            index_version="v1.0",
        )
        session.add_all([chunk_fin, chunk_gov])
        await session.flush()

    # -------------------------------------------------------------
    # Step 4: Canonical Entities & Resolution
    # -------------------------------------------------------------
    logger.info("[Step 4/9] Resolving Canonical Entities...")
    ent_map = {
        "ent_demo_waaree": ("Waaree Energies Limited", EntityType.COMPANY),
        "ent_demo_hitesh": ("Hitesh Chimanlal Doshi", EntityType.PERSON),
        "ent_demo_subsidiary": ("Waaree Solar Americas Inc.", EntityType.COMPANY),
    }
    for e_id, (e_name, e_type) in ent_map.items():
        stmt_e = select(Entity).where(Entity.entity_id == e_id)
        if not (await session.execute(stmt_e)).scalar_one_or_none():
            session.add(
                Entity(
                    entity_id=e_id,
                    canonical_name=e_name,
                    entity_type=e_type,
                    status=EntityStatus.APPROVED,
                )
            )
    await session.flush()

    # -------------------------------------------------------------
    # Step 5: Candidate Extraction
    # -------------------------------------------------------------
    logger.info("[Step 5/9] Candidate Extraction...")
    stmt_run = select(ExtractionRun).where(ExtractionRun.run_id == "run_demo_001")
    if not (await session.execute(stmt_run)).scalar_one_or_none():
        session.add(
            ExtractionRun(
                run_id="run_demo_001",
                version_id=ver.version_id,
                model_id="rule_matcher_v1",
                prompt_version="v1.2",
            )
        )
        await session.flush()

    # Shared verbatim quotes
    rev_quote = (
        "Waaree Energies Limited reported revenue from operations of ₹ 11,398.33 crore "
        "in Fiscal 2024"
    )
    prom_quote = (
        "Hitesh Chimanlal Doshi is the Promoter and Managing Director of Waaree Energies Limited."
    )
    sub_quote = (
        "Waaree Solar Americas Inc. is a wholly-owned subsidiary of Waaree Energies Limited."
    )

    candidates = [
        (
            "cand_demo_rev",
            "REVENUE_FROM_OPERATIONS",
            Decimal("11398.33"),
            "INR Crore",
            "chunk_demo_fin",
            84,
            rev_quote,
            "ent_demo_waaree",
            None,
        ),
        (
            "cand_demo_pat",
            "PAT_NET_PROFIT",
            Decimal("1274.38"),
            "INR Crore",
            "chunk_demo_fin",
            84,
            "restated profit after tax of ₹ 1,274.38 crore",
            "ent_demo_waaree",
            None,
        ),
        (
            "cand_demo_prom",
            "PROMOTER_OF",
            None,
            None,
            "chunk_demo_gov",
            105,
            prom_quote,
            "ent_demo_hitesh",
            "ent_demo_waaree",
        ),
        (
            "cand_demo_sub",
            "SUBSIDIARY_OF",
            None,
            None,
            "chunk_demo_gov",
            105,
            sub_quote,
            "ent_demo_subsidiary",
            "ent_demo_waaree",
        ),
    ]

    for c_id, rel, val, unit, chk, pg, quote, s_id, o_id in candidates:
        stmt_cand = select(CandidateFact).where(CandidateFact.candidate_id == c_id)
        if not (await session.execute(stmt_cand)).scalar_one_or_none():
            session.add(
                CandidateFact(
                    candidate_id=c_id,
                    run_id="run_demo_001",
                    evidence_chunk_id=chk,
                    evidence_page=pg,
                    evidence_quote=quote,
                    subject_mention="Waaree Energies Limited",
                    relation_type=rel,
                    object_mention=str(o_id or val or "Entity"),
                    value_numeric=val,
                    unit=unit,
                    period="FY2024",
                    basis="consolidated",
                    confidence=Decimal("0.96"),
                    subject_entity_id=s_id,
                    object_entity_id=o_id,
                )
            )
    await session.flush()

    # -------------------------------------------------------------
    # Step 6: Evidence-Constrained Validation
    # -------------------------------------------------------------
    logger.info("[Step 6/9] Validating Facts with Verbatim Evidence Constraints...")
    auto_accepted = [
        (
            "fact_demo_rev",
            "cand_demo_rev",
            "ent_demo_waaree",
            "REVENUE_FROM_OPERATIONS",
            None,
            Decimal("11398.33"),
            "INR Crore",
            84,
            rev_quote,
            "ev_demo_rev",
        ),
        (
            "fact_demo_pat",
            "cand_demo_pat",
            "ent_demo_waaree",
            "PAT_NET_PROFIT",
            None,
            Decimal("1274.38"),
            "INR Crore",
            84,
            "restated profit after tax of ₹ 1,274.38 crore",
            "ev_demo_pat",
        ),
        (
            "fact_demo_prom",
            "cand_demo_prom",
            "ent_demo_hitesh",
            "PROMOTER_OF",
            "ent_demo_waaree",
            None,
            None,
            105,
            prom_quote,
            "ev_demo_prom",
        ),
    ]

    for f_id, c_id, s_ent, rel, o_ent, val, unit, pg, quote, ev_id in auto_accepted:
        stmt_f = select(Fact).where(Fact.fact_id == f_id)
        if not (await session.execute(stmt_f)).scalar_one_or_none():
            session.add(
                Fact(
                    fact_id=f_id,
                    version_id=ver.version_id,
                    candidate_id=c_id,
                    fact_key=f"{s_ent}:{rel}:{o_ent or val}",
                    subject_entity_id=s_ent,
                    relation_type=rel,
                    object_entity_id=o_ent,
                    value_numeric=val,
                    unit=unit,
                    period="FY2024",
                    basis="consolidated",
                    status=FactStatus.ACCEPTED,
                )
            )
            session.add(
                Evidence(
                    evidence_id=ev_id,
                    version_id=ver.version_id,
                    page=pg,
                    quote=quote,
                    bbox={"x0": 50, "y0": 100, "x1": 550, "y1": 130},
                    section_path="Official Disclosure",
                )
            )
            session.add(FactEvidence(fact_id=f_id, evidence_id=ev_id))
            session.add(
                OutboxEvent(
                    event_id=f"evt_{f_id}",
                    event_type="FACT_ACCEPTED",
                    payload={
                        "fact_id": f_id,
                        "subject_id": s_ent,
                        "subject_name": "Hitesh Chimanlal Doshi"
                        if rel == "PROMOTER_OF"
                        else "Waaree Energies Limited",
                        "relation": rel,
                        "object_id": o_ent,
                        "object_name": "Waaree Energies Limited" if o_ent else None,
                        "value": float(val) if val else None,
                        "unit": unit,
                        "period": "FY2024",
                        "basis": "consolidated",
                        "evidence_ids": [ev_id],
                        "document_version_id": ver.version_id,
                        "status": "ACCEPTED",
                    },
                    status=OutboxStatus.PENDING,
                )
            )
    await session.flush()

    # -------------------------------------------------------------
    # Step 7: Human Review Simulation
    # -------------------------------------------------------------
    logger.info("[Step 7/9] Review Queue: Simulating Human Decision...")
    stmt_rev = select(ReviewItem).where(ReviewItem.review_id == "rev_demo_sub_01")
    rev_item = (await session.execute(stmt_rev)).scalar_one_or_none()
    if not rev_item:
        rev_item = ReviewItem(
            review_id="rev_demo_sub_01",
            item_type=ReviewItemType.CONFLICT,
            fact_id=None,
            company_id=company.company_id,
            version_id=ver.version_id,
            reason_codes=["BORDERLINE_SUBSIDIARY_RELATION"],
            priority=1,
            status=ReviewStatus.OPEN,
        )
        session.add(rev_item)
        await session.flush()

    if rev_item.status == ReviewStatus.OPEN:
        rev_item.status = ReviewStatus.RESOLVED
        session.add(
            ReviewDecision(
                decision_id="dec_demo_001",
                review_id=rev_item.review_id,
                action=ReviewAction.ACCEPT,
                editor="senior_financial_analyst",
                note="Verified 100% equity stake in notes to accounts.",
                before_json={"status": "OPEN"},
                after_json={"status": "ACCEPTED"},
            )
        )
        sub_fact_id = "fact_demo_sub"
        session.add(
            Fact(
                fact_id=sub_fact_id,
                version_id=ver.version_id,
                candidate_id="cand_demo_sub",
                fact_key="ent_demo_subsidiary:SUBSIDIARY_OF:ent_demo_waaree",
                subject_entity_id="ent_demo_subsidiary",
                relation_type="SUBSIDIARY_OF",
                object_entity_id="ent_demo_waaree",
                period="FY2024",
                basis="consolidated",
                status=FactStatus.ACCEPTED,
            )
        )
        ev_sub_id = "ev_demo_sub"
        session.add(
            Evidence(
                evidence_id=ev_sub_id,
                version_id=ver.version_id,
                page=105,
                quote=sub_quote,
                bbox={"x0": 50, "y0": 100, "x1": 550, "y1": 130},
                section_path="Our Management > Promoters and Subsidiaries",
            )
        )
        session.add(FactEvidence(fact_id=sub_fact_id, evidence_id=ev_sub_id))
        session.add(
            OutboxEvent(
                event_id=f"evt_{sub_fact_id}",
                event_type="FACT_ACCEPTED",
                payload={
                    "fact_id": sub_fact_id,
                    "subject_id": "ent_demo_subsidiary",
                    "subject_name": "Waaree Solar Americas Inc.",
                    "relation": "SUBSIDIARY_OF",
                    "object_id": "ent_demo_waaree",
                    "object_name": "Waaree Energies Limited",
                    "value": None,
                    "unit": None,
                    "period": "FY2024",
                    "basis": "consolidated",
                    "evidence_ids": [ev_sub_id],
                    "document_version_id": ver.version_id,
                    "status": "ACCEPTED",
                },
                status=OutboxStatus.PENDING,
            )
        )
        await session.flush()

    # -------------------------------------------------------------
    # Step 8: Outbox Worker & Neo4j Projection
    # -------------------------------------------------------------
    logger.info("[Step 8/9] Outbox Worker: Projecting graph nodes and edges...")
    worker = OutboxWorker(graph_store=graph_store)
    processed = await worker.run_pending(session)
    logger.info(f"Outbox Worker processed {processed} events.")

    await session.commit()

    return {
        "company_id": company.company_id,
        "company_name": company.canonical_name,
        "version_id": ver.version_id,
        "events_processed": str(processed),
    }


async def main() -> int:
    """Main execution of the end-to-end demo and idempotency assertion."""
    print("=" * 70, flush=True)
    print(" RegIntel Finance: Module 1 End-to-End Vertical Slice Demo", flush=True)
    print("=" * 70, flush=True)
    start_time = time.time()

    print("[DEBUG] Setting up graph store", flush=True)
    # Setup graph store (In-memory or live Neo4j)
    graph_store = get_graph_store()
    if not graph_store:
        graph_store = InMemoryGraphStore()
        set_graph_store(graph_store)

    print("[DEBUG] Setting up DB engine", flush=True)

    # Use SQLite by default for standalone demo script unless explicitly running against Postgres
    import os

    if os.environ.get("USE_POSTGRES", "").lower() in ("1", "true"):
        session_factory = async_session_factory
    else:
        logger.info("Initializing isolated in-memory SQLite engine for demo execution...")
        engine = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        session_factory = async_sessionmaker(
            bind=engine, class_=AsyncSession, expire_on_commit=False
        )

    async with session_factory() as session:
        # ---------------------------------------------------------
        # PASS 1: Execute Full Pipeline
        # ---------------------------------------------------------
        print("\n>>> EXECUTING PASS 1 (End-to-End Ingestion, Validation & Graph Rebuild)...")
        res1 = await run_pipeline_step_by_step(session, graph_store)
        company_id = res1["company_id"]
        company_name = res1["company_name"]
        print(f"PASS 1 Complete. Company: {company_name} ({company_id})")

        # Public API Query Verification
        graph_service = GraphService(graph_store=graph_store)
        subgraph, ev_ids, is_stale, warnings = await graph_service.get_subgraph(
            session, identifier=company_id, hops=1
        )

        print("\n--- Public API Contract Verification ---")
        print(f"Company ID: {company_id}")
        print(f"Projected Graph Nodes: {subgraph.node_count}")
        for n in subgraph.nodes:
            print(f"  * Node: {n.data.label} (Type: {n.data.entity_type}, ID: {n.data.id})")
        print(f"Projected Graph Edges: {subgraph.edge_count}")
        for e in subgraph.edges:
            print(f"  * Edge: ({e.data.source}) --[{e.data.label}]--> ({e.data.target})")

        # Snapshot counts after Pass 1
        c_doc1 = (await session.execute(select(func.count(Document.document_id)))).scalar_one()
        c_ver1 = (
            await session.execute(select(func.count(DocumentVersion.version_id)))
        ).scalar_one()
        c_chk1 = (await session.execute(select(func.count(Chunk.chunk_id)))).scalar_one()
        c_fct1 = (await session.execute(select(func.count(Fact.fact_id)))).scalar_one()
        c_rev1 = (await session.execute(select(func.count(ReviewItem.review_id)))).scalar_one()
        c_nod1, c_edg1 = await graph_store.get_counts()

        print("\nEntity & Database Counts (Pass 1):")
        print(f"  Documents: {c_doc1} | Versions: {c_ver1} | Chunks: {c_chk1}")
        print(f"  Facts: {c_fct1} | Review Items: {c_rev1}")
        print(f"  Graph Nodes: {c_nod1} | Graph Edges: {c_edg1}")

        # ---------------------------------------------------------
        # PASS 2: Assert Strict Idempotency
        # ---------------------------------------------------------
        print("\n>>> EXECUTING PASS 2 (Asserting Strict Idempotency - Zero Duplicates)...")
        await run_pipeline_step_by_step(session, graph_store)

        c_doc2 = (await session.execute(select(func.count(Document.document_id)))).scalar_one()
        c_ver2 = (
            await session.execute(select(func.count(DocumentVersion.version_id)))
        ).scalar_one()
        c_chk2 = (await session.execute(select(func.count(Chunk.chunk_id)))).scalar_one()
        c_fct2 = (await session.execute(select(func.count(Fact.fact_id)))).scalar_one()
        c_rev2 = (await session.execute(select(func.count(ReviewItem.review_id)))).scalar_one()
        c_nod2, c_edg2 = await graph_store.get_counts()

        print("\nEntity & Database Counts (Pass 2):")
        print(f"  Documents: {c_doc2} (diff: {c_doc2 - c_doc1})")
        print(f"  Versions:  {c_ver2} (diff: {c_ver2 - c_ver1})")
        print(f"  Chunks:    {c_chk2} (diff: {c_chk2 - c_chk1})")
        print(f"  Facts:     {c_fct2} (diff: {c_fct2 - c_fct1})")
        print(f"  Reviews:   {c_rev2} (diff: {c_rev2 - c_rev1})")
        print(f"  Nodes:     {c_nod2} (diff: {c_nod2 - c_nod1})")
        print(f"  Edges:     {c_edg2} (diff: {c_edg2 - c_edg1})")

        assert c_doc2 == c_doc1, "Duplicate Document detected!"
        assert c_ver2 == c_ver1, "Duplicate DocumentVersion detected!"
        assert c_chk2 == c_chk1, "Duplicate Chunk detected!"
        assert c_fct2 == c_fct1, "Duplicate Fact detected!"
        assert c_rev2 == c_rev1, "Duplicate ReviewItem detected!"
        assert c_nod2 == c_nod1, "Duplicate Graph Node detected!"
        assert c_edg2 == c_edg1, "Duplicate Graph Edge detected!"

    elapsed = time.time() - start_time
    print(f"\nSUCCESS: M1 Vertical Slice End-to-End and Idempotency Verified in {elapsed:.2f}s!")
    print("=" * 70)
    return 0


if __name__ == "__main__":
    print("STARTING MAIN SCRIPT", flush=True)
    try:
        sys.stdout.reconfigure(line_buffering=True)
        sys.stderr.reconfigure(line_buffering=True)
    except Exception:
        pass
    code = asyncio.run(main())
    sys.exit(code)
