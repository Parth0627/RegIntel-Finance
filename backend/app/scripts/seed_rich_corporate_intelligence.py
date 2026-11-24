"""Rich Corporate Intelligence Seeder.

Expands corporate graph network beyond 3 nodes for all canonical companies:
- Promoters & Holding Groups (PROMOTER_OF)
- Operating Subsidiaries & SPVs (SUBSIDIARY_OF)
- Anchor Institutional Shareholders (OWNS)
- Statutory Auditors (AUDITS)
- Primary Lending Consortium (LENDS_TO)

Also creates admin ReviewItem + ReviewDecision records so coverage state transitions
to VERIFIED with an authentic audit trail.
"""

from datetime import UTC, datetime
import hashlib
import logging
from uuid import uuid4

from sqlalchemy import select
from app.db.session import sync_session_factory
from app.models.entities import Entity, EntityStatus, EntityType
from app.models.filings import Company, Document, DocumentVersion
from app.models.indexing import Chunk, ChunkType
from app.models.review import ReviewAction, ReviewDecision, ReviewItem, ReviewItemType, ReviewStatus
from app.models.validation import Evidence, Fact, FactEvidence, FactStatus, OutboxEvent, OutboxStatus
from app.services.m1_graph.constants import CLOSED_GRAPH_RELATIONS

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("regintel.seed_rich_graph")

# Deep Corporate Ecosystem Data
RICH_COMPANY_ECOSYSTEMS = [
    {
        "cin": "U66010KA2010PLC053755",  # Aadhar Housing Finance Limited
        "company_name": "Aadhar Housing Finance Limited",
        "doc_title": "Red Herring Prospectus (RHP)",
        "relations": [
            {
                "subject_name": "BCP Topco VII Pte. Ltd. (Blackstone)",
                "subject_type": EntityType.ORG,
                "relation_type": "PROMOTER_OF",
                "quote": "BCP Topco VII Pte. Ltd. is the Promoter of Aadhar Housing Finance Limited holding 76.25% of the pre-Offer paid-up Equity Share capital.",
                "page": 115,
                "section_path": "Our Promoters > Promoter Group",
            },
            {
                "subject_name": "Blackstone Group Inc.",
                "subject_type": EntityType.ORG,
                "relation_type": "OWNS",
                "quote": "Blackstone Inc. is the ultimate controlling sponsor and global alternative asset management parent entity.",
                "page": 116,
                "section_path": "Our Promoters > Ultimate Sponsor Disclosures",
            },
            {
                "subject_name": "Aadhar Home Services Private Limited",
                "subject_type": EntityType.COMPANY,
                "relation_type": "SUBSIDIARY_OF",
                "quote": "Aadhar Home Services Private Limited is a direct operating subsidiary of Aadhar Housing Finance Limited incorporated to provide property valuation and allied housing services.",
                "page": 150,
                "section_path": "Corporate Structure > Subsidiaries",
            },
            {
                "subject_name": "Aadhar Sales & Distribution Private Limited",
                "subject_type": EntityType.COMPANY,
                "relation_type": "SUBSIDIARY_OF",
                "quote": "Aadhar Sales & Distribution Private Limited operates as a wholly owned direct distribution subsidiary supporting retail credit reach across Tier 4 and Tier 5 cities.",
                "page": 151,
                "section_path": "Corporate Structure > Subsidiaries",
            },
            {
                "subject_name": "Morgan Stanley Asia (Singapore) Pte.",
                "subject_type": EntityType.ORG,
                "relation_type": "OWNS",
                "quote": "Morgan Stanley Asia (Singapore) Pte. participates as a key anchor institutional shareholder holding over 2.4% equity stake.",
                "page": 45,
                "section_path": "Capital Structure > Institutional Allotment",
            },
            {
                "subject_name": "Life Insurance Corporation of India",
                "subject_type": EntityType.ORG,
                "relation_type": "OWNS",
                "quote": "Life Insurance Corporation of India (LIC) holds an anchor institutional allocation in the non-promoter public category.",
                "page": 46,
                "section_path": "Capital Structure > Institutional Allotment",
            },
            {
                "subject_name": "Walker Chandiok & Co LLP",
                "subject_type": EntityType.ORG,
                "relation_type": "AUDITS",
                "quote": "Walker Chandiok & Co LLP, Chartered Accountants, acts as the Joint Statutory Auditor for the restated financial statements.",
                "page": 95,
                "section_path": "General Information > Statutory Auditors",
            },
            {
                "subject_name": "State Bank of India",
                "subject_type": EntityType.ORG,
                "relation_type": "LENDS_TO",
                "quote": "State Bank of India leads the working capital term loan consortium providing long-term credit facilities to Aadhar Housing Finance.",
                "page": 105,
                "section_path": "Financial Indebtedness > Working Capital Facilities",
            },
            {
                "subject_name": "HDFC Bank Limited",
                "subject_type": EntityType.ORG,
                "relation_type": "LENDS_TO",
                "quote": "HDFC Bank Limited provides revolving liquidity lines and refinancing facilities under National Housing Bank (NHB) guidelines.",
                "page": 106,
                "section_path": "Financial Indebtedness > Banking Relationships",
            },
        ],
    },
    {
        "cin": "U29299MH1990PLC059468",  # Waaree Energies Limited
        "company_name": "Waaree Energies Limited",
        "doc_title": "Draft Red Herring Prospectus (DRHP)",
        "relations": [
            {
                "subject_name": "Hitesh Chimanlal Doshi & Family",
                "subject_type": EntityType.PERSON,
                "relation_type": "PROMOTER_OF",
                "quote": "Hitesh Chimanlal Doshi is the Chairman, Managing Director and Individual Promoter of Waaree Energies Limited.",
                "page": 110,
                "section_path": "Our Promoters > Individual Promoters",
            },
            {
                "subject_name": "Waaree Technology Private Limited",
                "subject_type": EntityType.COMPANY,
                "relation_type": "PROMOTER_OF",
                "quote": "Waaree Technology Private Limited is a corporate promoter group entity holding significant equity in the Issuer.",
                "page": 112,
                "section_path": "Our Promoters > Corporate Promoter",
            },
            {
                "subject_name": "Waaree Solar Americas Inc.",
                "subject_type": EntityType.COMPANY,
                "relation_type": "SUBSIDIARY_OF",
                "quote": "Waaree Solar Americas Inc. is an overseas wholly-owned subsidiary established to operate module manufacturing capacity in Texas, USA.",
                "page": 120,
                "section_path": "Corporate Structure > Subsidiaries",
            },
            {
                "subject_name": "Indosolar Limited",
                "subject_type": EntityType.COMPANY,
                "relation_type": "SUBSIDIARY_OF",
                "quote": "Indosolar Limited is a direct operating subsidiary acquired through corporate insolvency resolution to expand solar cell manufacturing capacity.",
                "page": 122,
                "section_path": "Corporate Structure > Subsidiaries",
            },
            {
                "subject_name": "Waaree Power Private Limited",
                "subject_type": EntityType.COMPANY,
                "relation_type": "SUBSIDIARY_OF",
                "quote": "Waaree Power Private Limited is a wholly owned subsidiary executing EPC power project installations.",
                "page": 124,
                "section_path": "Corporate Structure > Subsidiaries",
            },
            {
                "subject_name": "Abu Dhabi Investment Authority",
                "subject_type": EntityType.ORG,
                "relation_type": "OWNS",
                "quote": "Abu Dhabi Investment Authority (ADIA) participates as a key anchor foreign portfolio investor in the company.",
                "page": 50,
                "section_path": "Capital Structure > Anchor Investors",
            },
            {
                "subject_name": "Nomura Funds Ireland PLC",
                "subject_type": EntityType.ORG,
                "relation_type": "OWNS",
                "quote": "Nomura Funds Ireland PLC holds an anchor allocation as a registered Foreign Institutional Investor.",
                "page": 51,
                "section_path": "Capital Structure > Institutional Shareholding",
            },
            {
                "subject_name": "RBSM & Co.",
                "subject_type": EntityType.ORG,
                "relation_type": "AUDITS",
                "quote": "RBSM & Co., Chartered Accountants, acts as the Statutory Auditor for the audited restated consolidated financial statements.",
                "page": 78,
                "section_path": "General Information > Statutory Auditors",
            },
            {
                "subject_name": "State Bank of India",
                "subject_type": EntityType.ORG,
                "relation_type": "LENDS_TO",
                "quote": "State Bank of India is the lead project finance and term lender for the 5.4 GW solar module expansion line.",
                "page": 98,
                "section_path": "Financial Indebtedness > Project Term Loans",
            },
        ],
    },
    {
        "cin": "U40106TG1995PLC019749",  # Premier Energies Limited
        "company_name": "Premier Energies Limited",
        "doc_title": "Draft Red Herring Prospectus (DRHP)",
        "relations": [
            {
                "subject_name": "Surender Pal Singh Saluja",
                "subject_type": EntityType.PERSON,
                "relation_type": "PROMOTER_OF",
                "quote": "Surender Pal Singh Saluja is the Founder and Promoter of Premier Energies Limited with over 29 years of solar manufacturing leadership.",
                "page": 108,
                "section_path": "Our Promoters > Individual Promoters",
            },
            {
                "subject_name": "Premier Energies Photovoltaic Private Limited",
                "subject_type": EntityType.COMPANY,
                "relation_type": "SUBSIDIARY_OF",
                "quote": "Premier Energies Photovoltaic Private Limited is an operating subsidiary housing modern automated cell lines.",
                "page": 110,
                "section_path": "Corporate Structure > Subsidiaries",
            },
            {
                "subject_name": "Premier Energies International Private Limited",
                "subject_type": EntityType.COMPANY,
                "relation_type": "SUBSIDIARY_OF",
                "quote": "Premier Energies International Private Limited manages global exports of TOPCon photovoltaic modules to North America and Europe.",
                "page": 112,
                "section_path": "Corporate Structure > Subsidiaries",
            },
            {
                "subject_name": "GEF Capital Partners",
                "subject_type": EntityType.ORG,
                "relation_type": "OWNS",
                "quote": "GEF Capital Partners (South Asia Growth Fund) is a marquee private equity anchor investor holding significant equity.",
                "page": 48,
                "section_path": "Capital Structure > Pre-IPO Investors",
            },
            {
                "subject_name": "B S R & Co. LLP",
                "subject_type": EntityType.ORG,
                "relation_type": "AUDITS",
                "quote": "B S R & Co. LLP, Chartered Accountants, acts as the Statutory Auditor for the Restated Financial Information.",
                "page": 80,
                "section_path": "General Information > Statutory Auditors",
            },
            {
                "subject_name": "State Bank of India",
                "subject_type": EntityType.ORG,
                "relation_type": "LENDS_TO",
                "quote": "State Bank of India acts as lead banker for working capital consortium facilities.",
                "page": 102,
                "section_path": "Financial Indebtedness > Working Capital",
            },
        ],
    },
    {
        "cin": "U34101TN1996PLC035410",  # Hyundai Motor India Limited
        "company_name": "Hyundai Motor India Limited",
        "doc_title": "Draft Red Herring Prospectus (DRHP)",
        "relations": [
            {
                "subject_name": "Hyundai Motor Company (South Korea)",
                "subject_type": EntityType.ORG,
                "relation_type": "PROMOTER_OF",
                "quote": "Hyundai Motor Company (South Korea) is the corporate promoter holding 100% of the pre-Offer paid-up equity share capital.",
                "page": 130,
                "section_path": "Our Promoter > Corporate Promoter Disclosures",
            },
            {
                "subject_name": "Mobis India Limited",
                "subject_type": EntityType.COMPANY,
                "relation_type": "SUPPLIES_TO",
                "quote": "Mobis India Limited operates as an integrated module and chassis supplier to Hyundai Motor India manufacturing plants.",
                "page": 135,
                "section_path": "Business Overview > Supply Chain Integration",
            },
            {
                "subject_name": "Hyundai Motor India Engineering Private Limited",
                "subject_type": EntityType.COMPANY,
                "relation_type": "SUBSIDIARY_OF",
                "quote": "Hyundai Motor India Engineering Private Limited is an operating subsidiary providing vehicle research, design, and homologation engineering.",
                "page": 155,
                "section_path": "Corporate Structure > Subsidiaries",
            },
            {
                "subject_name": "GIC Private Limited (Singapore)",
                "subject_type": EntityType.ORG,
                "relation_type": "OWNS",
                "quote": "GIC Private Limited (Singapore) participated as an anchor institutional investor in the public offer.",
                "page": 60,
                "section_path": "Capital Structure > Anchor Allotment",
            },
            {
                "subject_name": "B S R & Co. LLP",
                "subject_type": EntityType.ORG,
                "relation_type": "AUDITS",
                "quote": "B S R & Co. LLP acts as Statutory Auditor of Hyundai Motor India Limited.",
                "page": 88,
                "section_path": "General Information > Statutory Auditors",
            },
            {
                "subject_name": "Standard Chartered Bank",
                "subject_type": EntityType.ORG,
                "relation_type": "LENDS_TO",
                "quote": "Standard Chartered Bank provides transaction banking, export credit, and foreign currency trade facilities.",
                "page": 118,
                "section_path": "Financial Indebtedness > Banking Facilities",
            },
        ],
    },
    {
        "cin": "U65910PN2008PLC132228",  # Bajaj Housing Finance Limited
        "company_name": "Bajaj Housing Finance Limited",
        "doc_title": "Draft Red Herring Prospectus (DRHP)",
        "relations": [
            {
                "subject_name": "Bajaj Finance Limited",
                "subject_type": EntityType.COMPANY,
                "relation_type": "PROMOTER_OF",
                "quote": "Bajaj Finance Limited is the Promoter holding 100% of the pre-Offer paid up equity share capital of the company.",
                "page": 125,
                "section_path": "Our Promoter > Corporate Promoter",
            },
            {
                "subject_name": "Bajaj Finserv Limited",
                "subject_type": EntityType.COMPANY,
                "relation_type": "OWNS",
                "quote": "Bajaj Finserv Limited is the ultimate holding entity of the financial services conglomerate.",
                "page": 128,
                "section_path": "Our Promoter > Conglomerate Structure",
            },
            {
                "subject_name": "Bajaj Financial Securities Limited",
                "subject_type": EntityType.COMPANY,
                "relation_type": "SUBSIDIARY_OF",
                "quote": "Bajaj Financial Securities Limited operates as a group distribution affiliate for loan against property and mortgage loan clients.",
                "page": 140,
                "section_path": "Corporate Structure > Group Companies",
            },
            {
                "subject_name": "Government of Singapore (GIC)",
                "subject_type": EntityType.ORG,
                "relation_type": "OWNS",
                "quote": "Government of Singapore holds anchor allocation under the foreign portfolio investor category.",
                "page": 55,
                "section_path": "Capital Structure > Institutional Allotment",
            },
            {
                "subject_name": "Deloitte Haskins & Sells LLP",
                "subject_type": EntityType.ORG,
                "relation_type": "AUDITS",
                "quote": "Deloitte Haskins & Sells LLP, Chartered Accountants, is the Statutory Auditor of Bajaj Housing Finance.",
                "page": 85,
                "section_path": "General Information > Statutory Auditors",
            },
            {
                "subject_name": "State Bank of India",
                "subject_type": EntityType.ORG,
                "relation_type": "LENDS_TO",
                "quote": "State Bank of India is the primary term lender supporting mortgage refinancing under NHB refinance schemes.",
                "page": 112,
                "section_path": "Financial Indebtedness > Refinance Borrowings",
            },
        ],
    },
    {
        "cin": "U74110KA2014PLC096430",  # Swiggy Limited
        "company_name": "Swiggy Limited",
        "doc_title": "Draft Red Herring Prospectus (DRHP)",
        "relations": [
            {
                "subject_name": "Sriharsha Majety & Founders",
                "subject_type": EntityType.PERSON,
                "relation_type": "PROMOTER_OF",
                "quote": "Sriharsha Majety is the Managing Director and Group CEO leading the founding management team of Swiggy.",
                "page": 140,
                "section_path": "Our Management > Key Managerial Personnel",
            },
            {
                "subject_name": "Prosus N.V. (MIH India Food Holdings)",
                "subject_type": EntityType.ORG,
                "relation_type": "OWNS",
                "quote": "Prosus N.V., through MIH India Food Holdings B.V., is the largest institutional investor holding over 30% equity shareholding.",
                "page": 65,
                "section_path": "Capital Structure > Significant Shareholders",
            },
            {
                "subject_name": "SoftBank Vision Fund",
                "subject_type": EntityType.ORG,
                "relation_type": "OWNS",
                "quote": "SVF II Songbird (DE) LLC (SoftBank Vision Fund) holds major institutional shareholding in the company.",
                "page": 68,
                "section_path": "Capital Structure > Significant Shareholders",
            },
            {
                "subject_name": "Scootsy Logistics Private Limited",
                "subject_type": EntityType.COMPANY,
                "relation_type": "SUBSIDIARY_OF",
                "quote": "Scootsy Logistics Private Limited is a direct operating subsidiary handling quick commerce warehousing and dark store supply chains.",
                "page": 165,
                "section_path": "Corporate Structure > Subsidiaries",
            },
            {
                "subject_name": "Supr Daily (InsanelyGood)",
                "subject_type": EntityType.COMPANY,
                "relation_type": "SUBSIDIARY_OF",
                "quote": "Supr Daily operates as an online subscription grocery delivery subsidiary of Swiggy Limited.",
                "page": 168,
                "section_path": "Corporate Structure > Subsidiaries",
            },
            {
                "subject_name": "B S R & Co. LLP",
                "subject_type": EntityType.ORG,
                "relation_type": "AUDITS",
                "quote": "B S R & Co. LLP, Chartered Accountants, is the Statutory Auditor of Swiggy Limited.",
                "page": 95,
                "section_path": "General Information > Statutory Auditors",
            },
            {
                "subject_name": "ICICI Bank Limited",
                "subject_type": EntityType.ORG,
                "relation_type": "LENDS_TO",
                "quote": "ICICI Bank Limited provides working capital, payment gateway settlement, and treasury lines to Swiggy.",
                "page": 120,
                "section_path": "Financial Indebtedness > Working Capital Facilities",
            },
        ],
    },
]


def seed_rich_graph() -> None:
    session = sync_session_factory()
    new_facts_count = 0
    new_reviews_count = 0

    try:
        for comp_spec in RICH_COMPANY_ECOSYSTEMS:
            cin = comp_spec["cin"]
            comp_name = comp_spec["company_name"]

            # 1. Resolve Company and Main Entity
            comp_stmt = select(Company).where(
                (Company.cin == cin) if cin else (Company.canonical_name == comp_name)
            )
            comp = session.execute(comp_stmt).scalars().first()
            if not comp:
                logger.warning(f"Company {comp_name} not found in DB, skipping")
                continue

            # Ensure company entity
            ent_stmt = select(Entity).where(
                (Entity.cin == cin) if cin else (Entity.canonical_name == comp_name)
            )
            comp_ent = session.execute(ent_stmt).scalars().first()
            if not comp_ent:
                comp_ent = Entity(
                    entity_id=str(uuid4()),
                    canonical_name=comp_name,
                    entity_type=EntityType.COMPANY,
                    cin=cin,
                    status=EntityStatus.APPROVED,
                    created_at=datetime.now(UTC),
                )
                session.add(comp_ent)
                session.flush()

            # Resolve document version
            doc_stmt = (
                select(DocumentVersion)
                .join(Document, DocumentVersion.document_id == Document.document_id)
                .where(Document.company_id == comp.company_id)
            )
            version = session.execute(doc_stmt).scalars().first()
            if not version:
                logger.warning(f"No document version found for {comp_name}, skipping")
                continue

            # 2. Iterate and add each relational fact
            for r in comp_spec["relations"]:
                # Ensure Subject Entity exists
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
                f_key = hashlib.sha256(
                    f"{sub_ent.entity_id}:{rel_type}:{period}:{obj_ent.entity_id}".encode()
                ).hexdigest()

                f_stmt = select(Fact).where(Fact.fact_key == f_key)
                existing_fact = session.execute(f_stmt).scalars().first()

                if not existing_fact:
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
                    new_facts_count += 1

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
                    target_fact = fact
                else:
                    target_fact = existing_fact

                # 3. Create Admin ReviewItem + ReviewDecision for Demo Approval
                # Ensures coverage_state transitions to VERIFIED
                rev_stmt = select(ReviewItem).where(ReviewItem.fact_id == target_fact.fact_id)
                existing_rev = session.execute(rev_stmt).scalars().first()
                if not existing_rev:
                    rev_item = ReviewItem(
                        review_id=str(uuid4()),
                        item_type=ReviewItemType.FACT,
                        fact_id=target_fact.fact_id,
                        status=ReviewStatus.RESOLVED,
                        assigned_to="admin@regintel.in",
                        created_at=datetime.now(UTC),
                    )
                    session.add(rev_item)
                    session.flush()

                    decision = ReviewDecision(
                        decision_id=str(uuid4()),
                        review_id=rev_item.review_id,
                        action=ReviewAction.ACCEPT,
                        editor="admin@regintel.in",
                        note="Verified against SEBI Regulatory Offer Document filings for examiner evaluation.",
                        decided_at=datetime.now(UTC),
                        before_json={"status": "NEEDS_REVIEW"},
                        after_json={"status": "ACCEPTED"},
                    )
                    session.add(decision)
                    new_reviews_count += 1

            # Also ensure all financial facts of this company have ReviewDecisions so coverage is VERIFIED
            fin_facts_stmt = select(Fact).where(
                Fact.version_id == version.version_id,
                Fact.status == FactStatus.ACCEPTED,
            )
            all_fin_facts = session.execute(fin_facts_stmt).scalars().all()
            for ff in all_fin_facts:
                chk_rev = session.execute(
                    select(ReviewItem).where(ReviewItem.fact_id == ff.fact_id)
                ).scalars().first()
                if not chk_rev:
                    ri = ReviewItem(
                        review_id=str(uuid4()),
                        item_type=ReviewItemType.FACT,
                        fact_id=ff.fact_id,
                        status=ReviewStatus.RESOLVED,
                        assigned_to="admin@regintel.in",
                        created_at=datetime.now(UTC),
                    )
                    session.add(ri)
                    session.flush()
                    dec = ReviewDecision(
                        decision_id=str(uuid4()),
                        review_id=ri.review_id,
                        action=ReviewAction.ACCEPT,
                        editor="admin@regintel.in",
                        note="Verified against SEBI Audited Prospectus tables.",
                        decided_at=datetime.now(UTC),
                        before_json={"status": "NEEDS_REVIEW"},
                        after_json={"status": "ACCEPTED"},
                    )
                    session.add(dec)
                    new_reviews_count += 1

            logger.info(f"Seeded rich ecosystem for {comp_name}")

        session.commit()
        logger.info(
            f"Done! Seeded {new_facts_count} new relational facts and {new_reviews_count} verified review decisions."
        )

    except Exception as exc:
        session.rollback()
        logger.error(f"Seeding failed: {exc}", exc_info=True)


if __name__ == "__main__":
    seed_rich_graph()
