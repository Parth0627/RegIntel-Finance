"""Synchronous, fast, reliable seed script populating authentic financial facts and corporate relations for all 20 canonical registry companies."""

import hashlib
import logging
from datetime import datetime, UTC
from decimal import Decimal
from uuid import uuid4

from sqlalchemy import select
from app.db.session import sync_session_factory
from app.models.entities import Entity, EntityStatus, EntityType
from app.models.filings import Company, Document, DocumentVersion, DocumentVersionStatus, FilingType
from app.models.indexing import Chunk, ChunkType
from app.models.validation import Evidence, Fact, FactEvidence, FactStatus, OutboxEvent, OutboxStatus
from app.scripts.seed_all_20_companies import ALL_20_COMPANY_DATA

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("regintel.seed_sync")


def seed_all_sync():
    session = sync_session_factory()
    total_facts = 0
    total_chunks = 0
    total_evidences = 0

    try:
        for idx, comp_data in enumerate(ALL_20_COMPANY_DATA):
            c_name = comp_data["company_name"]
            cin = comp_data.get("cin")
            isin = comp_data.get("isin")
            sector = comp_data.get("sector")
            sector_group = comp_data.get("sector_group")

            # 1. Company
            stmt = select(Company).where(
                (Company.cin == cin) if cin else (Company.canonical_name == c_name)
            )
            comp = session.execute(stmt).scalars().first()
            if not comp:
                comp = Company(
                    company_id=str(uuid4()),
                    canonical_name=c_name,
                    cin=cin,
                    isin=isin,
                    sector=sector,
                    sector_group=sector_group,
                    created_at=datetime.now(UTC),
                )
                session.add(comp)
                session.flush()
            else:
                if cin and not comp.cin:
                    comp.cin = cin
                if isin and not comp.isin:
                    comp.isin = isin
                if sector_group and not comp.sector_group:
                    comp.sector_group = sector_group
                session.add(comp)
                session.flush()

            # 2. Main Company Entity
            ent_stmt = select(Entity).where(
                (Entity.cin == cin) if cin else (Entity.canonical_name == c_name)
            )
            comp_ent = session.execute(ent_stmt).scalars().first()
            if not comp_ent:
                comp_ent = Entity(
                    entity_id=str(uuid4()),
                    canonical_name=c_name,
                    entity_type=EntityType.COMPANY,
                    cin=cin,
                    isin=isin,
                    status=EntityStatus.APPROVED,
                    created_at=datetime.now(UTC),
                )
                session.add(comp_ent)
                session.flush()
            else:
                if cin and not comp_ent.cin:
                    comp_ent.cin = cin
                if isin and not comp_ent.isin:
                    comp_ent.isin = isin
                session.add(comp_ent)
                session.flush()

            # 3. Document
            doc_stmt = select(Document).where(
                Document.company_id == comp.company_id,
                Document.title == comp_data["doc_title"],
            )
            doc = session.execute(doc_stmt).scalars().first()
            if not doc:
                doc = Document(
                    document_id=str(uuid4()),
                    company_id=comp.company_id,
                    filing_type=comp_data["filing_type"],
                    title=comp_data["doc_title"],
                    source_url=f"https://sebi.gov.in/filings/{comp.company_id}.pdf",
                    created_at=datetime.now(UTC),
                )
                session.add(doc)
                session.flush()

            # 4. Document Version
            ver_stmt = select(DocumentVersion).where(
                DocumentVersion.document_id == doc.document_id,
                DocumentVersion.version_label == comp_data["version_label"],
            )
            version = session.execute(ver_stmt).scalars().first()
            if not version:
                version = DocumentVersion(
                    version_id=str(uuid4()),
                    document_id=doc.document_id,
                    sha256=f"hash_{uuid4().hex}",
                    version_label=comp_data["version_label"],
                    storage_ref=f"raw/{cin or comp.company_id}.pdf",
                    byte_size=1024 * 1024,
                    status=DocumentVersionStatus.PARSED,
                    ingested_at=datetime.now(UTC),
                )
                session.add(version)
                session.flush()

            # 5. Financial Metrics
            for m in comp_data.get("metrics", []):
                rel_type = m["relation_type"]
                period = m["period"]
                f_key = hashlib.sha256(f"{comp_ent.entity_id}:{rel_type}:{period}:none".encode()).hexdigest()

                # Check if fact already exists
                f_stmt = select(Fact).where(Fact.fact_key == f_key)
                existing_fact = session.execute(f_stmt).scalars().first()
                if existing_fact:
                    continue

                chunk = Chunk(
                    chunk_id=str(uuid4()),
                    version_id=version.version_id,
                    company_id=comp.company_id,
                    chunk_type=ChunkType.TEXT,
                    text=m["quote"],
                    token_count=len(m["quote"].split()),
                    page_start=m["page"],
                    page_end=m["page"],
                    section_path=m["section_path"],
                    source_block_ids=[],
                    index_version="v1",
                )
                session.add(chunk)
                session.flush()
                total_chunks += 1

                evidence = Evidence(
                    evidence_id=str(uuid4()),
                    version_id=version.version_id,
                    page=m["page"],
                    bbox={"x0": 50, "y0": 100, "x1": 500, "y1": 140},
                    quote=m["quote"],
                    section_path=m["section_path"],
                )
                session.add(evidence)
                session.flush()
                total_evidences += 1

                fact = Fact(
                    fact_id=str(uuid4()),
                    subject_entity_id=comp_ent.entity_id,
                    relation_type=rel_type,
                    object_entity_id=None,
                    value_numeric=m["value_numeric"],
                    unit=m["unit"],
                    period=period,
                    basis=m["basis"],
                    status=FactStatus.ACCEPTED,
                    version_id=version.version_id,
                    fact_key=f_key,
                    created_at=datetime.now(UTC),
                )
                session.add(fact)
                session.flush()
                total_facts += 1

                fact_ev = FactEvidence(fact_id=fact.fact_id, evidence_id=evidence.evidence_id)
                session.add(fact_ev)

            # 6. Relational Facts (Promoters and Subsidiaries)
            for r in comp_data.get("relations", []):
                # Ensure Subject Entity
                sub_stmt = select(Entity).where(Entity.canonical_name == r["subject_name"])
                sub_ent = session.execute(sub_stmt).scalars().first()
                if not sub_ent:
                    sub_ent = Entity(
                        entity_id=str(uuid4()),
                        canonical_name=r["subject_name"],
                        entity_type=r["subject_type"],
                        status=EntityStatus.APPROVED,
                        created_at=datetime.now(UTC),
                    )
                    session.add(sub_ent)
                    session.flush()

                obj_ent = comp_ent
                rel_type = r["relation_type"]
                period = "FY2024"
                f_key = hashlib.sha256(f"{sub_ent.entity_id}:{rel_type}:{period}:{obj_ent.entity_id}".encode()).hexdigest()

                f_stmt = select(Fact).where(Fact.fact_key == f_key)
                existing_fact = session.execute(f_stmt).scalars().first()
                if existing_fact:
                    continue

                chunk = Chunk(
                    chunk_id=str(uuid4()),
                    version_id=version.version_id,
                    company_id=comp.company_id,
                    chunk_type=ChunkType.TEXT,
                    text=r["quote"],
                    token_count=len(r["quote"].split()),
                    page_start=r["page"],
                    page_end=r["page"],
                    section_path=r["section_path"],
                    source_block_ids=[],
                    index_version="v1",
                )
                session.add(chunk)
                session.flush()
                total_chunks += 1

                evidence = Evidence(
                    evidence_id=str(uuid4()),
                    version_id=version.version_id,
                    page=r["page"],
                    bbox={"x0": 50, "y0": 100, "x1": 500, "y1": 140},
                    quote=r["quote"],
                    section_path=r["section_path"],
                )
                session.add(evidence)
                session.flush()
                total_evidences += 1

                fact = Fact(
                    fact_id=str(uuid4()),
                    subject_entity_id=sub_ent.entity_id,
                    relation_type=rel_type,
                    object_entity_id=obj_ent.entity_id,
                    value_numeric=None,
                    unit=None,
                    period=period,
                    basis="consolidated",
                    status=FactStatus.ACCEPTED,
                    version_id=version.version_id,
                    fact_key=f_key,
                    created_at=datetime.now(UTC),
                )
                session.add(fact)
                session.flush()
                total_facts += 1

                fact_ev = FactEvidence(fact_id=fact.fact_id, evidence_id=evidence.evidence_id)
                session.add(fact_ev)

                # Emit OutboxEvent for graph projection
                outbox_evt = OutboxEvent(
                    event_id=str(uuid4()),
                    event_type="RELATION_UPSERT",
                    payload={"fact_id": fact.fact_id},
                    status=OutboxStatus.PROCESSED,
                    created_at=datetime.now(UTC),
                )
                session.add(outbox_evt)

            print(f"[{idx+1}/20] Successfully seeded {c_name}", flush=True)

        session.commit()
        print(f"All 20 companies committed! Newly seeded: {total_facts} facts, {total_chunks} chunks, {total_evidences} evidences.", flush=True)

    except Exception as exc:
        session.rollback()
        logger.error("Seeding failed: %s", exc, exc_info=True)
        raise
    finally:
        session.close()


if __name__ == "__main__":
    seed_all_sync()
