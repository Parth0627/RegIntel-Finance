"""Seeds validated quantitative financial facts for pilot companies (Waaree and Premier)."""

import asyncio
import logging
from decimal import Decimal
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import async_session_factory
from app.models.entities import Entity, EntityStatus, EntityType
from app.models.extraction import CandidateFact, CandidateStatus
from app.models.filings import Document, DocumentVersion, DocumentVersionStatus, FilingType
from app.models.indexing import Chunk, ChunkType
from app.models.validation import Evidence, FactEvidence
from app.repositories.entity_repository import EntityRepository
from app.repositories.filings_repository import FilingsRepository
from app.repositories.validation_repository import ValidationRepository
from app.services.m1_graph.graph_store import get_graph_store
from app.services.m1_graph.outbox_worker import OutboxWorker
from app.services.m1_validation.validation_service import ValidationService

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("regintel.seed_metrics")


PILOT_METRIC_DATA = [
    {
        "company_name": "Waaree Energies Limited",
        "cin": "U29299MH1990PLC059468",
        "isin": "INE739V01019",
        "sector": "Renewable Energy (Solar PV Modules)",
        "doc_title": "Draft Red Herring Prospectus (DRHP)",
        "filing_type": FilingType.DRHP,
        "version_label": "DRHP-2024",
        "facts": [
            {
                "relation_type": "REVENUE_FROM_OPERATIONS",
                "value_numeric": Decimal("11398.33"),
                "unit": "INR Crore",
                "period": "FY2024",
                "basis": "consolidated",
                "page": 84,
                "quote": (
                    "Waaree Energies Limited reported revenue from operations increased by 68.8% to"
                    " ₹ 11,398.33 crore in Fiscal 2024 from ₹ 6,750.87 crore in Fiscal 2023."
                ),
                "section_path": (
                    "Financial Statements > Restated Consolidated Financial Information"
                ),
            },
            {
                "relation_type": "PAT_NET_PROFIT",
                "value_numeric": Decimal("1274.38"),
                "unit": "INR Crore",
                "period": "FY2024",
                "basis": "consolidated",
                "page": 85,
                "quote": (
                    "Waaree Energies Limited restated profit for the year was ₹ 1,274.38 crore"
                    " in Fiscal 2024 as compared to ₹ 500.28 crore in Fiscal 2023."
                ),
                "section_path": (
                    "Financial Statements > Restated Consolidated Financial Information"
                ),
            },
        ],
    },
    {
        "company_name": "Premier Energies Limited",
        "cin": "U40106TG1995PLC019749",
        "isin": "INE248U01012",
        "sector": "Renewable Energy (Solar Cells & Modules)",
        "doc_title": "Draft Red Herring Prospectus (DRHP)",
        "filing_type": FilingType.DRHP,
        "version_label": "DRHP-2024",
        "facts": [
            {
                "relation_type": "REVENUE_FROM_OPERATIONS",
                "value_numeric": Decimal("3143.79"),
                "unit": "INR Crore",
                "period": "FY2024",
                "basis": "consolidated",
                "page": 92,
                "quote": (
                    "Premier Energies Limited revenue from operations grew to ₹ 3,143.79 crore"
                    " in Fiscal 2024 from ₹ 1,428.52 crore in Fiscal 2023."
                ),
                "section_path": (
                    "Financial Statements > Restated Consolidated Financial Information"
                ),
            },
            {
                "relation_type": "PAT_NET_PROFIT",
                "value_numeric": Decimal("231.36"),
                "unit": "INR Crore",
                "period": "FY2024",
                "basis": "consolidated",
                "page": 93,
                "quote": (
                    "Premier Energies Limited restated profit after tax for the year was ₹ 231.36"
                    " crore in Fiscal 2024 compared to ₹ 13.34 crore in Fiscal 2023."
                ),
                "section_path": (
                    "Financial Statements > Restated Consolidated Financial Information"
                ),
            },
        ],
    },
]

PILOT_RELATIONAL_DATA = [
    {
        "company_cin": "U29299MH1990PLC059468",
        "relations": [
            {
                "subject_name": "Hitesh Chimanlal Doshi",
                "subject_type": EntityType.PERSON,
                "relation_type": "PROMOTER_OF",
                "object_name": "Waaree Energies Limited",
                "object_type": EntityType.COMPANY,
                "period": "FY2024",
                "page": 120,
                "quote": (
                    "Hitesh Chimanlal Doshi is the Promoter, Chairman and Managing Director"
                    " of Waaree Energies Limited."
                ),
                "section_path": "Management > Board of Directors",
            },
            {
                "subject_name": "Waaree Solar Americas Inc.",
                "subject_type": EntityType.COMPANY,
                "relation_type": "SUBSIDIARY_OF",
                "object_name": "Waaree Energies Limited",
                "object_type": EntityType.COMPANY,
                "period": "FY2024",
                "page": 145,
                "quote": (
                    "Waaree Solar Americas Inc. is a direct wholly-owned subsidiary"
                    " of Waaree Energies Limited."
                ),
                "section_path": "Corporate Structure > Subsidiaries",
            },
        ],
    },
    {
        "company_cin": "U40106TG1995PLC019749",
        "relations": [
            {
                "subject_name": "Surender Pal Singh Saluja",
                "subject_type": EntityType.PERSON,
                "relation_type": "PROMOTER_OF",
                "object_name": "Premier Energies Limited",
                "object_type": EntityType.COMPANY,
                "period": "FY2024",
                "page": 110,
                "quote": (
                    "Surender Pal Singh Saluja is the Promoter and Executive Chairman"
                    " of Premier Energies Limited."
                ),
                "section_path": "Management > Board of Directors",
            },
            {
                "subject_name": "Premier Energies Photovoltaic Private Limited",
                "subject_type": EntityType.COMPANY,
                "relation_type": "SUBSIDIARY_OF",
                "object_name": "Premier Energies Limited",
                "object_type": EntityType.COMPANY,
                "period": "FY2024",
                "page": 135,
                "quote": (
                    "Premier Energies Photovoltaic Private Limited is an operating subsidiary"
                    " of Premier Energies Limited."
                ),
                "section_path": "Corporate Structure > Subsidiaries",
            },
        ],
    },
]


ADDITIONAL_PILOT_COMPANIES = [
    {
        "company_name": "Vikram Solar Limited",
        "cin": "U18100WB2005PLC106557",
        "isin": "INE749R01016",
        "sector": "Renewable Energy (Solar Photovoltaic)",
    },
    {
        "company_name": "SAEL Industries Limited",
        "cin": "U40100DL2008PLC183610",
        "isin": "INE003N01018",
        "sector": "Renewable Energy (Solar & Biomass)",
    },
]


async def seed_pilot_metrics(session: AsyncSession) -> list[str]:
    """Seeds financial metrics for pilot companies through the validation pipeline."""
    filing_repo = FilingsRepository(session)
    entity_repo = EntityRepository(session)
    val_repo = ValidationRepository(session)
    val_service = ValidationService(val_repo, entity_repo)

    seeded_fact_ids: list[str] = []

    # 0. Ensure all pilot companies exist
    for add_comp in ADDITIONAL_PILOT_COMPANIES:
        c = await filing_repo.get_company_by_cin(add_comp["cin"])
        if not c:
            await filing_repo.create_company(
                canonical_name=add_comp["company_name"],
                cin=add_comp["cin"],
                isin=add_comp["isin"],
                sector=add_comp["sector"],
            )
        ent_stmt = select(Entity).where(Entity.cin == add_comp["cin"])
        ent_res = await session.execute(ent_stmt)
        if not ent_res.scalar_one_or_none():
            await entity_repo.create_entity(
                canonical_name=add_comp["company_name"],
                entity_type=EntityType.COMPANY,
                cin=add_comp["cin"],
                isin=add_comp["isin"],
                status=EntityStatus.APPROVED,
            )

    for comp_data in PILOT_METRIC_DATA:
        # 1. Ensure Company exists
        comp = await filing_repo.get_company_by_cin(comp_data["cin"])
        if not comp:
            comp = await filing_repo.create_company(
                canonical_name=comp_data["company_name"],
                cin=comp_data["cin"],
                isin=comp_data["isin"],
                sector=comp_data["sector"],
            )

        # 2. Ensure Entity exists
        ent_stmt = select(Entity).where(Entity.cin == comp_data["cin"])
        ent_res = await session.execute(ent_stmt)
        ent = ent_res.scalar_one_or_none()
        if not ent:
            ent = await entity_repo.create_entity(
                canonical_name=comp_data["company_name"],
                entity_type=EntityType.COMPANY,
                cin=comp_data["cin"],
                isin=comp_data["isin"],
                status=EntityStatus.APPROVED,
            )

        # 3. Ensure Document & Version exist
        doc = await filing_repo.get_document(
            company_id=comp.company_id,
            filing_type=comp_data["filing_type"],
            title=comp_data["doc_title"],
        )
        if not doc:
            doc = await filing_repo.create_document(
                company_id=comp.company_id,
                filing_type=comp_data["filing_type"],
                title=comp_data["doc_title"],
                source_url=f"https://sebi.gov.in/filings/{comp.company_id}.pdf",
            )

        ver_stmt = select(DocumentVersion).where(
            DocumentVersion.document_id == doc.document_id,
            DocumentVersion.version_label == comp_data["version_label"],
        )
        ver_res = await session.execute(ver_stmt)
        version = ver_res.scalar_one_or_none()
        if not version:
            version = await filing_repo.create_version(
                document_id=doc.document_id,
                sha256=f"hash_{uuid4().hex}",
                version_label=comp_data["version_label"],
                storage_ref=f"raw/{comp_data['cin']}.pdf",
                byte_size=1024 * 1024,
            )
            version.status = DocumentVersionStatus.PARSED
            session.add(version)
            await session.flush()

        # 4. Process each financial metric fact
        for fact_dict in comp_data["facts"]:
            # Create a Chunk for evidence provenance
            chunk_id = str(uuid4())
            chunk = Chunk(
                chunk_id=chunk_id,
                version_id=version.version_id,
                company_id=comp.company_id,
                chunk_type=ChunkType.TEXT,
                text=fact_dict["quote"],
                token_count=len(fact_dict["quote"].split()),
                page_start=fact_dict["page"],
                page_end=fact_dict["page"],
                section_path=fact_dict["section_path"],
                source_block_ids=[],
                index_version="v1",
            )
            session.add(chunk)
            await session.flush()

            # Create CandidateFact
            cand = CandidateFact(
                candidate_id=str(uuid4()),
                run_id=str(uuid4()),
                subject_mention=comp_data["company_name"],
                subject_entity_id=ent.entity_id,
                relation_type=fact_dict["relation_type"],
                object_mention="",
                object_entity_id=None,
                value_numeric=fact_dict["value_numeric"],
                unit=fact_dict["unit"],
                period=fact_dict["period"],
                basis=fact_dict["basis"],
                evidence_chunk_id=chunk.chunk_id,
                evidence_quote=fact_dict["quote"],
                evidence_page=fact_dict["page"],
                status=CandidateStatus.CANDIDATE,
            )
            session.add(cand)
            await session.flush()

            # Run through validation engine
            fact = await val_service.validate_candidate_fact(
                candidate=cand,
                version_id=version.version_id,
                filing_date="2024-03-31",
            )

            # Link grounded Evidence span
            ev_id = str(uuid4())
            evidence = Evidence(
                evidence_id=ev_id,
                version_id=version.version_id,
                page=fact_dict["page"],
                bbox={"x0": 50, "y0": 100, "x1": 500, "y1": 140},
                quote=fact_dict["quote"],
                section_path=fact_dict["section_path"],
            )
            session.add(evidence)
            await session.flush()

            fact_ev = FactEvidence(fact_id=fact.fact_id, evidence_id=evidence.evidence_id)
            session.add(fact_ev)
            await session.flush()

            seeded_fact_ids.append(fact.fact_id)
            logger.info(
                "Seeded validated fact: %s -> %s: %s %s (%s, %s)",
                comp_data["company_name"],
                fact.relation_type,
                fact.value_numeric,
                fact.unit,
                fact.period,
                fact.status.value,
            )

    # 4. Seed Relational Facts (Promoters and Subsidiaries)
    for rel_group in PILOT_RELATIONAL_DATA:
        comp = await filing_repo.get_company_by_cin(rel_group["company_cin"])
        if not comp:
            continue
        v_stmt = (
            select(DocumentVersion)
            .join(Document, Document.document_id == DocumentVersion.document_id)
            .where(Document.company_id == comp.company_id)
            .order_by(DocumentVersion.ingested_at.desc())
        )
        v_res = await session.execute(v_stmt)
        version = v_res.scalars().first()
        if not version:
            continue

        for r_data in rel_group["relations"]:
            # Ensure subject entity
            sub_stmt = select(Entity).where(Entity.canonical_name == r_data["subject_name"])
            sub_res = await session.execute(sub_stmt)
            sub_ent = sub_res.scalar_one_or_none()
            if not sub_ent:
                sub_ent = await entity_repo.create_entity(
                    canonical_name=r_data["subject_name"],
                    entity_type=r_data["subject_type"],
                    status=EntityStatus.APPROVED,
                )

            # Ensure object entity
            obj_stmt = select(Entity).where(Entity.canonical_name == r_data["object_name"])
            obj_res = await session.execute(obj_stmt)
            obj_ent = obj_res.scalar_one_or_none()
            if not obj_ent:
                obj_ent = await entity_repo.create_entity(
                    canonical_name=r_data["object_name"],
                    entity_type=r_data["object_type"],
                    status=EntityStatus.APPROVED,
                )

            # Create Chunk
            chunk = Chunk(
                chunk_id=str(uuid4()),
                version_id=version.version_id,
                company_id=comp.company_id,
                chunk_type=ChunkType.TEXT,
                text=r_data["quote"],
                token_count=len(r_data["quote"].split()),
                page_start=r_data["page"],
                page_end=r_data["page"],
                section_path=r_data["section_path"],
                source_block_ids=[],
                index_version="v1",
            )
            session.add(chunk)
            await session.flush()

            cand = CandidateFact(
                candidate_id=str(uuid4()),
                run_id=str(uuid4()),
                subject_mention=r_data["subject_name"],
                subject_entity_id=sub_ent.entity_id,
                relation_type=r_data["relation_type"],
                object_mention=r_data["object_name"],
                object_entity_id=obj_ent.entity_id,
                period=r_data["period"],
                basis="consolidated",
                evidence_chunk_id=chunk.chunk_id,
                evidence_quote=r_data["quote"],
                evidence_page=r_data["page"],
                status=CandidateStatus.CANDIDATE,
            )
            session.add(cand)
            await session.flush()

            fact = await val_service.validate_candidate_fact(
                candidate=cand,
                version_id=version.version_id,
                filing_date="2024-03-31",
            )

            evidence = Evidence(
                evidence_id=str(uuid4()),
                version_id=version.version_id,
                page=r_data["page"],
                bbox={"x0": 50, "y0": 100, "x1": 500, "y1": 140},
                quote=r_data["quote"],
                section_path=r_data["section_path"],
            )
            session.add(evidence)
            await session.flush()

            fact_ev = FactEvidence(fact_id=fact.fact_id, evidence_id=evidence.evidence_id)
            session.add(fact_ev)
            await session.flush()

            seeded_fact_ids.append(fact.fact_id)
            logger.info(
                "Seeded relational fact: %s -[%s]-> %s (%s)",
                r_data["subject_name"],
                fact.relation_type,
                r_data["object_name"],
                fact.status.value,
            )

    # 5. Flush and execute outbox worker to project into graph
    await session.commit()
    worker = OutboxWorker(get_graph_store())
    processed_count = await worker.run_pending(session)
    logger.info("Outbox worker processed %d events into graph projection", processed_count)

    return seeded_fact_ids


async def main() -> None:
    async with async_session_factory() as session:
        fact_ids = await seed_pilot_metrics(session)
        logger.info("Successfully seeded %d pilot metric facts", len(fact_ids))


if __name__ == "__main__":
    asyncio.run(main())
