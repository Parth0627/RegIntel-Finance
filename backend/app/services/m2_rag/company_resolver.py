"""Company mention extraction and filing coverage resolver for M2.5."""

import re
from dataclasses import dataclass
from typing import Any
from sqlalchemy.orm import Session

from app.models.entities import Entity, EntityAlias, AliasStatus
from app.models.filings import Company, Document, DocumentVersion
from app.models.instruments import Instrument, InstrumentAlias, InstrumentEntityLink


@dataclass
class ResolvedCompany:
    """Resolved company with coverage status."""
    identifier: str
    canonical_name: str
    symbol: str | None
    entity_id: str | None
    company_id: str | None
    has_filing_evidence: bool
    size_bucket: str | None = None
    sector: str | None = None


def extract_period_and_basis(question: str) -> dict[str, str | None]:
    """Extract standard fiscal periods and accounting basis from free text."""
    filters: dict[str, str | None] = {"period": None, "basis": None, "doc_type": None}
    
    # Period extraction
    period_match = re.search(r"\b(FY\s?20\d\d|FY\s?\d\d|Q[1-4]\s?FY\s?\d\d)\b", question, re.IGNORECASE)
    if period_match:
        norm_period = period_match.group(1).upper().replace(" ", "")
        if norm_period.startswith("FY") and len(norm_period) == 4:
            norm_period = "FY20" + norm_period[2:]
        filters["period"] = norm_period

    # Basis extraction
    if re.search(r"\bconsolidated\b", question, re.IGNORECASE):
        filters["basis"] = "consolidated"
    elif re.search(r"\bstandalone\b", question, re.IGNORECASE):
        filters["basis"] = "standalone"

    # Doc type extraction
    if re.search(r"\bdrhp\b", question, re.IGNORECASE):
        filters["doc_type"] = "DRHP"
    elif re.search(r"\brhp\b", question, re.IGNORECASE):
        filters["doc_type"] = "RHP"
    elif re.search(r"\bannual\s*report\b", question, re.IGNORECASE):
        filters["doc_type"] = "ANNUAL_REPORT"

    return filters


def resolve_companies(
    session: Session,
    question: str,
    explicit_ids: list[str] | None = None,
) -> list[ResolvedCompany]:
    """Detect company mentions against instrument universe and filing entities."""
    resolved_map: dict[str, ResolvedCompany] = {}

    # 1. Fetch all instruments with entity links
    instruments = session.query(Instrument).all()
    # Fetch all covered M1 companies
    covered_companies = session.query(Company).filter(Company.is_active.is_(True)).all()
    covered_company_map = {c.company_id: c for c in covered_companies}
    
    # Pre-map entity_id to company_id if possible
    entity_to_comp: dict[str, Company] = {}
    for c in covered_companies:
        # Match entity with same canonical name or CIN
        ent = session.query(Entity).filter(
            (Entity.canonical_name == c.canonical_name) | (Entity.cin == c.cin)
        ).first()
        if ent:
            entity_to_comp[ent.entity_id] = c

    # Helper to check if entity or company has ingested filings/evidence
    def check_filing_coverage(ent_id: str | None, comp_id: str | None) -> bool:
        if comp_id and comp_id in covered_company_map:
            # Check if document exists
            has_doc = session.query(Document).filter(Document.company_id == comp_id).first()
            if has_doc:
                return True
        if ent_id:
            # Check if linked to covered company
            if ent_id in entity_to_comp:
                return True
        return False

    # A. Check explicit IDs first
    if explicit_ids:
        for ident in explicit_ids:
            ident_clean = ident.strip()
            # Match by instrument ID or symbol
            inst = session.query(Instrument).filter(
                (Instrument.instrument_id == ident_clean) | (Instrument.symbol == ident_clean.upper())
            ).first()
            if inst:
                ent_link = inst.entity_link
                ent_id = ent_link.entity_id if ent_link else None
                comp = entity_to_comp.get(ent_id) if ent_id else None
                comp_id = comp.company_id if comp else None
                has_filing = check_filing_coverage(ent_id, comp_id)
                resolved_map[inst.name] = ResolvedCompany(
                    identifier=inst.instrument_id,
                    canonical_name=inst.name,
                    symbol=inst.symbol,
                    entity_id=ent_id,
                    company_id=comp_id,
                    has_filing_evidence=has_filing,
                    size_bucket=inst.size_bucket,
                    sector=inst.sector,
                )
                continue

            # Match by company_id directly
            if ident_clean in covered_company_map:
                comp = covered_company_map[ident_clean]
                ent_id = next((e_id for e_id, c in entity_to_comp.items() if c.company_id == comp.company_id), None)
                resolved_map[comp.canonical_name] = ResolvedCompany(
                    identifier=comp.company_id,
                    canonical_name=comp.canonical_name,
                    symbol=None,
                    entity_id=ent_id,
                    company_id=comp.company_id,
                    has_filing_evidence=True,
                    sector=comp.sector,
                )

    # B. Match by mentions in question text
    q_lower = question.lower()
    
    # 1. Match against Instruments and aliases
    for inst in instruments:
        # Check symbol word match
        sym_matched = re.search(r"\b" + re.escape(inst.symbol.lower()) + r"\b", q_lower)
        # Check clean name substring
        name_clean = re.sub(r"\b(limited|ltd\.?|private|pvt\.?|inc\.?)\b", "", inst.name, flags=re.IGNORECASE).strip()
        name_matched = len(name_clean) > 3 and (name_clean.lower() in q_lower or q_lower in name_clean.lower())
        
        if sym_matched or name_matched:
            ent_link = inst.entity_link
            ent_id = ent_link.entity_id if ent_link else None
            comp = entity_to_comp.get(ent_id) if ent_id else None
            comp_id = comp.company_id if comp else None
            has_filing = check_filing_coverage(ent_id, comp_id)
            if inst.name not in resolved_map:
                resolved_map[inst.name] = ResolvedCompany(
                    identifier=inst.instrument_id,
                    canonical_name=inst.name,
                    symbol=inst.symbol,
                    entity_id=ent_id,
                    company_id=comp_id,
                    has_filing_evidence=has_filing,
                    size_bucket=inst.size_bucket,
                    sector=inst.sector,
                )

    # 2. Match against M1 covered companies not mapped to instruments
    for comp in covered_companies:
        c_clean = comp.canonical_name.lower().replace(" limited", "").replace(" ltd", "").replace(" private", "").strip()
        if len(c_clean) > 3 and c_clean in q_lower:
            if comp.canonical_name not in resolved_map:
                ent_id = next((e_id for e_id, c in entity_to_comp.items() if c.company_id == comp.company_id), None)
                resolved_map[comp.canonical_name] = ResolvedCompany(
                    identifier=comp.company_id,
                    canonical_name=comp.canonical_name,
                    symbol=None,
                    entity_id=ent_id,
                    company_id=comp.company_id,
                    has_filing_evidence=True,
                    sector=comp.sector,
                )

    # 3. Match against approved EntityAlias records (e.g. brand names "Waaree", "Premier", "Vikram")
    entity_aliases = session.query(EntityAlias).filter(EntityAlias.status == AliasStatus.APPROVED).all()
    for ea in entity_aliases:
        alias_norm = ea.normalized_alias.lower()
        if len(alias_norm) >= 4 and re.search(r"\b" + re.escape(alias_norm) + r"\b", q_lower):
            ent_id = ea.entity_id
            comp = entity_to_comp.get(ent_id)
            if comp and comp.canonical_name not in resolved_map:
                has_filing = check_filing_coverage(ent_id, comp.company_id)
                resolved_map[comp.canonical_name] = ResolvedCompany(
                    identifier=comp.company_id,
                    canonical_name=comp.canonical_name,
                    symbol=None,
                    entity_id=ent_id,
                    company_id=comp.company_id,
                    has_filing_evidence=has_filing,
                    sector=comp.sector,
                )

    return list(resolved_map.values())
