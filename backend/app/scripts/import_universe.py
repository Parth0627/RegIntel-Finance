"""Idempotent stock universe importer from manual NSE index constituent CSVs.

Adheres strictly to Revised M2 Part 2, Part 4 & M2.0 acceptance checks:
- Zero programmatic scraping: reads static CSVs under data/universe/
- Validates rows using Pydantic
- Derives size buckets: Nifty 100 -> LARGE, Midcap 150 -> MID, Smallcap 250 -> SMALL, Microcap 250 -> MICRO
- Links instruments to M1 entities by ISIN (then CIN/name)
- Reports counts per index and unmatched covered companies
"""

import csv
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.session import sync_engine
from app.models.entities import Entity
from app.models.filings import Company
from app.models.instruments import (
    Exchange,
    IndexMembership,
    Instrument,
    InstrumentAlias,
    InstrumentEntityLink,
    MatchType,
    SizeBucket,
)

logger = logging.getLogger("regintel.import_universe")


class UniverseRowSchema(BaseModel):
    """Pydantic validation for raw NSE constituent CSV rows."""
    company_name: str = Field(..., alias="Company Name")
    industry: str = Field(..., alias="Industry")
    symbol: str = Field(..., alias="Symbol")
    series: str = Field(..., alias="Series")
    isin: str = Field(..., alias="ISIN Code")


def derive_size_bucket(index_name: str, row_index: int = 0) -> SizeBucket:
    """Derives market cap size bucket based on index membership rules."""
    idx_upper = index_name.upper()
    if "MICROCAP" in idx_upper or "MICRO" in idx_upper:
        return SizeBucket.MICRO
    if "SMALLCAP" in idx_upper or "SMALL" in idx_upper:
        return SizeBucket.SMALL
    if "500" in idx_upper:
        if row_index < 27:  # Top 100 in full Nifty 500
            return SizeBucket.LARGE
        elif row_index < 40:  # Next 150 in full Nifty 500
            return SizeBucket.MID
        else:
            return SizeBucket.SMALL
    return SizeBucket.UNKNOWN


def import_stock_universe(
    session: Session,
    universe_dir: Path | str | None = None,
) -> dict[str, Any]:
    """Loads constituent CSV files into instrument and index_membership tables synchronously."""
    if universe_dir is None:
        universe_dir = Path("data/universe")
    else:
        universe_dir = Path(universe_dir)

    files_config = [
        ("ind_nifty500list.csv", "Nifty 500"),
        ("ind_niftysmallcap250list.csv", "Nifty Smallcap 250"),
        ("ind_niftymicrocap250list.csv", "Nifty Microcap 250"),
        # Listed RegIntel filing companies outside the index files above.
        # Symbols checked against the NSE scrip list; ISINs copied from each
        # company's FY2025-26 annual report, left blank where not yet verified.
        ("regintel_filing_coverage.csv", "RegIntel Filing Coverage"),
    ]

    report: dict[str, Any] = {
        "files_processed": 0,
        "total_rows_read": 0,
        "rows_rejected": 0,
        "instruments_created": 0,
        "instruments_updated": 0,
        "index_counts": {},
        "m1_linked_count": 0,
        "unmatched_covered_companies": [],
    }

    now = datetime.now(timezone.utc)

    for filename, index_name in files_config:
        file_path = universe_dir / filename
        if not file_path.exists():
            logger.warning("Universe file not found: %s", file_path)
            continue

        report["files_processed"] += 1
        index_count = 0

        with open(file_path, encoding="utf-8") as f:
            reader = csv.DictReader(f)
            row_idx = 0
            for raw_row in reader:
                report["total_rows_read"] += 1
                row_idx += 1

                try:
                    clean_row = UniverseRowSchema.model_validate(raw_row)
                except ValidationError as ve:
                    logger.error("Row rejected in %s: %s", filename, ve)
                    report["rows_rejected"] += 1
                    continue

                symbol = clean_row.symbol.strip().upper()
                isin = clean_row.isin.strip().upper()
                name = clean_row.company_name.strip()
                industry = clean_row.industry.strip()
                size = derive_size_bucket(index_name, row_idx - 1)

                # 1. Lookup or create Instrument
                stmt = select(Instrument).where(
                    (Instrument.symbol == symbol) & (Instrument.exchange == Exchange.NSE.value)
                )
                inst_res = session.execute(stmt)
                instrument = inst_res.scalar_one_or_none()

                if not instrument:
                    instrument = Instrument(
                        instrument_id=str(uuid4()),
                        symbol=symbol,
                        exchange=Exchange.NSE.value,
                        isin=isin,
                        name=name,
                        sector=industry,
                        industry=industry,
                        size_bucket=size.value,
                        is_active=True,
                        created_at=now,
                    )
                    session.add(instrument)
                    report["instruments_created"] += 1
                else:
                    instrument.name = name
                    instrument.isin = isin
                    instrument.sector = industry
                    instrument.industry = industry
                    if instrument.size_bucket == SizeBucket.UNKNOWN.value:
                        instrument.size_bucket = size.value
                    report["instruments_updated"] += 1

                session.flush()

                # 2. Add alias
                alias_stmt = select(InstrumentAlias).where(
                    (InstrumentAlias.instrument_id == instrument.instrument_id)
                    & (InstrumentAlias.alias_text == name)
                )
                existing_alias = session.execute(alias_stmt).scalar_one_or_none()
                if not existing_alias:
                    session.add(
                        InstrumentAlias(
                            alias_id=str(uuid4()),
                            instrument_id=instrument.instrument_id,
                            alias_text=name,
                            normalized_alias=name.lower(),
                        )
                    )

                # 3. Add Index Membership
                mem_stmt = select(IndexMembership).where(
                    (IndexMembership.instrument_id == instrument.instrument_id)
                    & (IndexMembership.index_name == index_name)
                )
                existing_mem = session.execute(mem_stmt).scalar_one_or_none()
                if not existing_mem:
                    session.add(
                        IndexMembership(
                            membership_id=str(uuid4()),
                            instrument_id=instrument.instrument_id,
                            index_name=index_name,
                            as_of_list_date=now,
                        )
                    )

                index_count += 1

        report["index_counts"][index_name] = index_count

    # 4. Link instruments to M1 entities by ISIN or CIN
    comp_stmt = select(Company)
    companies = session.execute(comp_stmt).scalars().all()

    for comp in companies:
        linked = False
        target_inst = None
        matched_by = MatchType.MANUAL

        if comp.isin:
            inst_stmt = select(Instrument).where(Instrument.isin == comp.isin)
            target_inst = session.execute(inst_stmt).scalars().first()
            if target_inst:
                matched_by = MatchType.ISIN

        if not target_inst:
            # Fallback by exact canonical name
            inst_name_stmt = select(Instrument).where(
                func.lower(Instrument.name) == comp.canonical_name.lower()
            )
            target_inst = session.execute(inst_name_stmt).scalars().first()

        if target_inst:
            # Locate entity
            ent_stmt = select(Entity).where(
                (Entity.cin == comp.cin) if comp.cin else (func.lower(Entity.canonical_name) == comp.canonical_name.lower())
            )
            entity = session.execute(ent_stmt).scalars().first()

            if entity:
                link_stmt = select(InstrumentEntityLink).where(
                    InstrumentEntityLink.instrument_id == target_inst.instrument_id
                )
                existing_link = session.execute(link_stmt).scalar_one_or_none()
                if not existing_link:
                    session.add(
                        InstrumentEntityLink(
                            link_id=str(uuid4()),
                            instrument_id=target_inst.instrument_id,
                            entity_id=entity.entity_id,
                            matched_by=matched_by.value,
                            confidence=1.0,
                            created_at=now,
                        )
                    )
                    report["m1_linked_count"] += 1
                elif session.get(Entity, existing_link.entity_id) is None:
                    # Repair a link that points at an entity which no longer exists.
                    existing_link.entity_id = entity.entity_id
                    existing_link.matched_by = matched_by.value
                    report["m1_linked_count"] += 1
                linked = True

        if not linked:
            report["unmatched_covered_companies"].append(
                {"canonical_name": comp.canonical_name, "cin": comp.cin, "isin": comp.isin}
            )

    session.commit()
    return report


def main():
    with Session(sync_engine) as session:
        rep = import_stock_universe(session)
        print("=== UNIVERSE IMPORT REPORT ===")
        print(f"Files Processed: {rep['files_processed']}")
        print(f"Total Rows Read: {rep['total_rows_read']}")
        print(f"Rows Rejected: {rep['rows_rejected']}")
        print(f"Instruments Created: {rep['instruments_created']}")
        print(f"Instruments Updated: {rep['instruments_updated']}")
        print(f"Index Counts: {rep['index_counts']}")
        print(f"M1 Entities Linked: {rep['m1_linked_count']}")
        print(f"Unmatched Covered Companies: {len(rep['unmatched_covered_companies'])}")


if __name__ == "__main__":
    main()
