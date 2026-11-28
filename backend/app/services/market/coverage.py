"""Sector group and filing coverage for listed instruments.

A stock "has filing data" only when it is linked to a registry company and
verified facts exist from that company's own filings (facts about the company,
from documents filed by the company). Lender or auditor mentions inside other
companies' filings do not count.
"""

from collections import defaultdict
from dataclasses import dataclass, field

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.entities import Entity
from app.models.filings import Company, Document, DocumentVersion
from app.models.instruments import Instrument, InstrumentEntityLink
from app.models.validation import Fact
from app.services.sector_groups import group_for_instrument

FILING_TYPE_LABELS: dict[str, str] = {
    "ANNUAL_REPORT": "Annual report",
    "RHP": "RHP",
    "DRHP": "DRHP",
    "PROSPECTUS": "Prospectus",
    "ADDENDUM": "Addendum",
    "CORRIGENDUM": "Corrigendum",
}


@dataclass
class InstrumentCoverage:
    sector_group: str
    registry_company: str | None = None
    filing_types: list[str] = field(default_factory=list)
    verified_fact_count: int = 0

    @property
    def has_filing_data(self) -> bool:
        return self.verified_fact_count > 0

    def as_dict(self) -> dict:
        return {
            "sector_group": self.sector_group,
            "registry_company": self.registry_company,
            "has_filing_data": self.has_filing_data,
            "filing_types": self.filing_types,
            "filing_labels": [FILING_TYPE_LABELS.get(t, t) for t in self.filing_types],
            "verified_fact_count": self.verified_fact_count,
        }


def _enum_value(v) -> str:
    return v.value if hasattr(v, "value") else str(v)


def build_coverage(db: Session, instruments: list[Instrument]) -> dict[str, InstrumentCoverage]:
    """Coverage for each instrument, keyed by instrument_id."""
    ids = [i.instrument_id for i in instruments]
    links = {
        link.instrument_id: link.entity_id
        for link in db.execute(
            select(InstrumentEntityLink).where(InstrumentEntityLink.instrument_id.in_(ids))
        ).scalars()
    } if ids else {}

    entities = {
        e.entity_id: e
        for e in db.execute(select(Entity).where(Entity.entity_id.in_(set(links.values())))).scalars()
    } if links else {}

    # Hidden companies (no valid filing on file) are left out, so their stocks get no filing badge
    companies = db.execute(select(Company).where(Company.is_active.is_(True))).scalars().all()
    by_cin = {c.cin: c for c in companies if c.cin}
    by_name = {c.canonical_name.lower(): c for c in companies}

    def company_for(entity: Entity | None) -> Company | None:
        if entity is None:
            return None
        if entity.cin and entity.cin in by_cin:
            return by_cin[entity.cin]
        return by_name.get((entity.canonical_name or "").lower())

    # Verified facts about each company, from that company's own documents.
    entity_company: dict[str, Company] = {}
    for ent_id in set(links.values()):
        comp = company_for(entities.get(ent_id))
        if comp is not None:
            entity_company[ent_id] = comp

    fact_counts: dict[str, int] = defaultdict(int)
    filing_types: dict[str, set[str]] = defaultdict(set)
    if entity_company:
        rows = db.execute(
            select(Fact.subject_entity_id, Document.company_id, Document.filing_type, func.count(Fact.fact_id))
            .join(DocumentVersion, DocumentVersion.version_id == Fact.version_id)
            .join(Document, Document.document_id == DocumentVersion.document_id)
            .where(Fact.subject_entity_id.in_(list(entity_company.keys())))
            .where(Fact.status == "ACCEPTED")
            .group_by(Fact.subject_entity_id, Document.company_id, Document.filing_type)
        ).all()
        for ent_id, company_id, ftype, count in rows:
            comp = entity_company.get(ent_id)
            if comp is None or comp.company_id != company_id:
                continue
            fact_counts[ent_id] += int(count)
            filing_types[ent_id].add(_enum_value(ftype))

    order = list(FILING_TYPE_LABELS.keys())
    result: dict[str, InstrumentCoverage] = {}
    for inst in instruments:
        ent_id = links.get(inst.instrument_id)
        comp = entity_company.get(ent_id) if ent_id else None
        group = group_for_instrument(
            inst.symbol,
            inst.sector,
            inst.name,
            registry_group=(comp.sector_group or comp.sector) if comp else None,
        )
        types = sorted(filing_types.get(ent_id, set()), key=lambda t: order.index(t) if t in order else 99)
        result[inst.instrument_id] = InstrumentCoverage(
            sector_group=group,
            registry_company=comp.canonical_name if comp else None,
            filing_types=types,
            verified_fact_count=fact_counts.get(ent_id, 0) if ent_id else 0,
        )
    return result
