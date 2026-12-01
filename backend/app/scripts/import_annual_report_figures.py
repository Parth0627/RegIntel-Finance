"""Import figures read from FY2025-26 annual reports, verified against the PDF page.

Each row of the figures CSV names a company (NSE symbol), the report file, the page, the
number exactly as printed and the line it was read from. A row is imported only if both
the printed number and the line appear on that page of that PDF; anything else is rejected
and reported. Imported figures become facts with page-level evidence, so the app can open
the real page.

CSV columns:
    symbol, company_name, cin, file, basis, unit, relation, period, value_as_printed, page, source_line

    unit: crore | lakh | million | thousand | rupees | count | percent
          Amounts (crore/lakh/million/thousand) are stored in INR crore.
    relation: one of RELATIONS below.

Relationships (a second CSV, --relationships) link a named person or firm to the company:
    symbol, file, relation, party_name, party_type, role, period, page, source_line
    relation: AUDITS | CEO_OF | CFO_OF | COMPANY_SECRETARY_OF | PROMOTER_OF | SUBSIDIARY_OF
    party_type: PERSON | ORG | COMPANY
A row is imported only if the party name and the quoted line are on that page.

Usage (from backend/, so storage paths match the API):
    PYTHONPATH=. python -m app.scripts.import_annual_report_figures ../data/imports/annual_report_figures_fy26.csv
    ... --dry-run     # verify rows only, write nothing
    PYTHONPATH=. python -m app.scripts.import_annual_report_figures --relationships ../data/imports/annual_report_relationships_fy26.csv

After importing relationships, restart the API: the Company Intelligence graph is an in-memory
projection that is rebuilt from the database at startup.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import logging
import os
import re
import shutil
import sys
import unicodedata
from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from uuid import uuid4

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.entities import Entity, EntityAlias, EntityStatus, EntityType
from app.models.extraction import ExtractionRun, ExtractionRunStatus
from app.models.filings import Company, Document, DocumentVersion, DocumentVersionStatus, FilingType
from app.models.instruments import Instrument, InstrumentEntityLink, MatchType
from app.models.validation import Evidence, Fact, FactEvidence, FactStatus
from app.repositories.validation_repository import compute_fact_key
from app.services.sector_groups import group_for_instrument

logger = logging.getLogger("regintel.import_annual_report_figures")

IMPORT_MODEL_ID = "annual_report_import"
IMPORT_VERSION = "v1"
DOCUMENT_TITLE = "Annual Report FY2025-26"

AMOUNT_UNITS = {
    "crore": Decimal("1"),
    "lakh": Decimal("0.01"),
    "million": Decimal("0.1"),
    "thousand": Decimal("0.0001"),
}
RELATIONS: dict[str, set[str]] = {
    # relation: allowed units
    "REVENUE_FROM_OPERATIONS": set(AMOUNT_UNITS),
    "PAT_NET_PROFIT": set(AMOUNT_UNITS),
    "TOTAL_EQUITY": set(AMOUNT_UNITS),
    "TOTAL_BORROWINGS": set(AMOUNT_UNITS),
    "EPS_BASIC": {"rupees"},
    "DIVIDEND_PER_SHARE": {"rupees"},
    "SHARES_OUTSTANDING": {"count"},
    "PROMOTER_HOLDING_PCT": {"percent"},
    "FII_HOLDING_PCT": {"percent"},
    "DII_HOLDING_PCT": {"percent"},
    "PUBLIC_HOLDING_PCT": {"percent"},
    "PROMOTER_PLEDGED_PCT": {"percent"},
    "GROSS_NPA_PCT": {"percent"},
    "NET_NPA_PCT": {"percent"},
    "CAPITAL_ADEQUACY_PCT": {"percent"},
    "CASA_PCT": {"percent"},
    "NET_INTEREST_MARGIN_PCT": {"percent"},
}
STORED_UNIT = {"rupees": "INR", "count": "Count", "percent": "%"}
PERIOD_RE = re.compile(r"^FY20\d\d$")


def normalize(text: str) -> str:
    """Comparable form of PDF text: unicode-normalised, one space between words."""
    text = unicodedata.normalize("NFKC", text).replace("\u00a0", " ")
    # Some PDFs put control characters (such as 0x03 or 0x08) between words; treat them as spaces
    text = "".join(" " if unicodedata.category(ch) == "Cc" else ch for ch in text)
    return re.sub(r"\s+", " ", text).strip().lower()


def parse_printed(value: str) -> Decimal:
    """'2,67,021' -> 267021; '(10.86)' or '-10.86' -> -10.86."""
    v = value.strip().replace(",", "").replace(" ", "")
    negative = v.startswith("(") and v.endswith(")")
    v = v.strip("()")
    try:
        d = Decimal(v)
    except InvalidOperation as exc:
        raise ValueError(f"not a number: {value!r}") from exc
    return -d if negative else d


@dataclass
class RowResult:
    line_no: int
    symbol: str
    relation: str
    period: str
    ok: bool
    reason: str = ""


@dataclass
class Report:
    rows: list[RowResult] = field(default_factory=list)
    facts_created: int = 0
    facts_existing: int = 0
    companies_created: list[str] = field(default_factory=list)
    links_created: list[str] = field(default_factory=list)

    @property
    def rejected(self) -> list[RowResult]:
        return [r for r in self.rows if not r.ok]


class PageCache:
    def __init__(self) -> None:
        self._docs: dict[Path, object] = {}
        self._pages: dict[tuple[Path, int], str] = {}

    def text(self, path: Path, page: int) -> str | None:
        """Normalised text of one page. Uses PyMuPDF; falls back to pypdf where the PyMuPDF
        library cannot load (for example when an application-control policy blocks its DLL)."""
        if path not in self._docs:
            self._docs[path] = _open_pdf(path)
        reader, count, get = self._docs[path]
        if page < 1 or page > count:
            return None
        key = (path, page)
        if key not in self._pages:
            self._pages[key] = normalize(get(page - 1))
        return self._pages[key]


def _open_pdf(path: Path):
    """Returns (document, page count, page-text function)."""
    try:
        import pymupdf

        doc = pymupdf.open(path)
        return doc, doc.page_count, lambda i: doc[i].get_text()
    except ImportError:
        from pypdf import PdfReader

        reader = PdfReader(str(path))
        return reader, len(reader.pages), lambda i: reader.pages[i].extract_text() or ""


def verify_row(row: dict, reports_dir: Path, pages: PageCache) -> tuple[bool, str, Decimal | None]:
    """Checks one row against its PDF page. Returns (ok, reason, value in stored unit)."""
    relation = row["relation"].strip().upper()
    unit = row["unit"].strip().lower()
    period = row["period"].strip().upper()
    if relation not in RELATIONS:
        return False, f"unknown relation {relation}", None
    if unit not in RELATIONS[relation]:
        return False, f"unit {unit!r} not allowed for {relation}", None
    if not PERIOD_RE.match(period):
        return False, f"period must look like FY2026, got {period!r}", None
    pdf = reports_dir / row["file"].strip()
    if not pdf.is_file():
        return False, f"file not found: {pdf.name}", None
    try:
        page = int(row["page"])
    except ValueError:
        return False, "page is not a number", None
    text = pages.text(pdf, page)
    if text is None:
        return False, f"page {page} is outside the PDF", None
    printed = row["value_as_printed"].strip()
    try:
        value = parse_printed(printed)
    except ValueError as exc:
        return False, str(exc), None
    if normalize(printed) not in text:
        return False, f"value {printed!r} is not on page {page}", None
    line = row["source_line"].strip()
    if not line or normalize(line) not in text:
        return False, f"source line is not on page {page}", None
    if normalize(printed) not in normalize(line):
        return False, "source line does not contain the value", None
    if unit in AMOUNT_UNITS:
        value = value * AMOUNT_UNITS[unit]
    return True, "", value


def _link_storage(pdf: Path, sha: str) -> str:
    """Places the PDF under the storage root (hard link, else copy); returns storage_ref."""
    base = Path(get_settings().STORAGE_PATH).resolve()
    ref = f"raw/annual_reports/{sha[:12]}_{re.sub(r'[^A-Za-z0-9._-]+', '_', pdf.name)}"
    target = base / ref
    if not target.exists():
        target.parent.mkdir(parents=True, exist_ok=True)
        try:
            os.link(pdf, target)
        except OSError:
            shutil.copy2(pdf, target)
    return ref


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _resolve_company(session: Session, row: dict, report: Report, now: datetime) -> tuple[Company, Entity]:
    """Company for the row's stock: the linked company if any, else by CIN, else created."""
    symbol = row["symbol"].strip().upper()
    inst = session.scalars(select(Instrument).where(Instrument.symbol == symbol)).first()
    if inst is None:
        raise ValueError(f"stock {symbol} is not in the instrument universe")

    entity = None
    link = session.scalars(select(InstrumentEntityLink).where(InstrumentEntityLink.instrument_id == inst.instrument_id)).first()
    if link is not None:
        entity = session.get(Entity, link.entity_id)

    cin = (row.get("cin") or "").strip().upper() or None
    name = (row.get("company_name") or "").strip() or inst.name
    company = None
    if entity is not None:
        if entity.cin:
            company = session.scalars(select(Company).where(Company.cin == entity.cin)).first()
        if company is None:
            company = session.scalars(select(Company).where(Company.canonical_name == entity.canonical_name)).first()
    if company is None and cin:
        company = session.scalars(select(Company).where(Company.cin == cin)).first()
    if company is None:
        company = Company(
            company_id=str(uuid4()),
            canonical_name=name,
            cin=cin,
            isin=inst.isin or None,
            sector=inst.sector or "Unclassified",
            sector_group=group_for_instrument(inst.symbol, inst.sector, inst.name),
            created_at=now,
        )
        session.add(company)
        report.companies_created.append(name)
    if entity is None:
        entity = session.scalars(select(Entity).where(Entity.cin == company.cin)).first() if company.cin else None
        if entity is None:
            # Reuse an existing entity with the same name (e.g. a bank first seen as a lender ORG)
            # rather than creating a duplicate; it becomes the company's entity.
            entity = session.scalars(
                select(Entity)
                .where(Entity.canonical_name == company.canonical_name)
                .order_by((Entity.entity_type == EntityType.COMPANY).desc())
            ).first()
            if entity is not None:
                entity.entity_type = EntityType.COMPANY
                entity.cin = entity.cin or company.cin
        if entity is None:
            entity = Entity(
                entity_id=str(uuid4()),
                entity_type=EntityType.COMPANY,
                canonical_name=company.canonical_name,
                cin=company.cin,
                isin=company.isin,
                status=EntityStatus.APPROVED,
                created_at=now,
            )
            session.add(entity)
            for alias in {company.canonical_name, inst.symbol, inst.name}:
                session.add(EntityAlias(alias_id=str(uuid4()), entity_id=entity.entity_id,
                                        alias_text=alias, normalized_alias=alias.lower()))
        session.flush()
        if link is None:
            session.add(InstrumentEntityLink(link_id=str(uuid4()), instrument_id=inst.instrument_id,
                                             entity_id=entity.entity_id, matched_by=MatchType.MANUAL.value,
                                             confidence=1.0, created_at=now))
            report.links_created.append(symbol)
        else:
            link.entity_id = entity.entity_id
    session.flush()
    return company, entity


def _version_for(session: Session, company: Company, pdf: Path, now: datetime) -> tuple[DocumentVersion, ExtractionRun]:
    doc = session.scalars(
        select(Document).where(
            Document.company_id == company.company_id,
            Document.filing_type == FilingType.ANNUAL_REPORT,
            Document.title == DOCUMENT_TITLE,
        )
    ).first()
    if doc is None:
        doc = Document(document_id=str(uuid4()), company_id=company.company_id, filing_type=FilingType.ANNUAL_REPORT,
                       title=DOCUMENT_TITLE, source_url=f"local:{pdf.name}", created_at=now)
        session.add(doc)
        session.flush()
    sha = _sha256(pdf)
    version = session.scalars(
        select(DocumentVersion).where(DocumentVersion.document_id == doc.document_id, DocumentVersion.sha256 == sha)
    ).first()
    if version is None:
        version = DocumentVersion(version_id=str(uuid4()), document_id=doc.document_id, sha256=sha,
                                  storage_ref=_link_storage(pdf, sha), byte_size=pdf.stat().st_size,
                                  status=DocumentVersionStatus.PARSED, ingested_at=now)
        session.add(version)
        session.flush()
    run = session.scalars(
        select(ExtractionRun).where(ExtractionRun.version_id == version.version_id, ExtractionRun.model_id == IMPORT_MODEL_ID)
    ).first()
    if run is None:
        run = ExtractionRun(run_id=str(uuid4()), version_id=version.version_id, model_id=IMPORT_MODEL_ID,
                            prompt_version=IMPORT_VERSION, status=ExtractionRunStatus.COMPLETED,
                            started_at=now, finished_at=now)
        session.add(run)
        session.flush()
    return version, run


def import_figures(session: Session, csv_path: Path, reports_dir: Path, dry_run: bool = False) -> Report:
    report = Report()
    pages = PageCache()
    now = datetime.now(UTC)
    with open(csv_path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))

    for idx, row in enumerate(rows, start=2):  # line 1 is the header
        symbol = (row.get("symbol") or "").strip().upper()
        relation = (row.get("relation") or "").strip().upper()
        period = (row.get("period") or "").strip().upper()
        ok, reason, value = verify_row(row, reports_dir, pages)
        if not ok:
            report.rows.append(RowResult(idx, symbol, relation, period, False, reason))
            continue
        if dry_run:
            report.rows.append(RowResult(idx, symbol, relation, period, True))
            continue
        try:
            company, entity = _resolve_company(session, row, report, now)
        except ValueError as exc:
            report.rows.append(RowResult(idx, symbol, relation, period, False, str(exc)))
            continue
        version, run = _version_for(session, company, reports_dir / row["file"].strip(), now)

        unit = row["unit"].strip().lower()
        stored_unit = "INR Crore" if unit in AMOUNT_UNITS else STORED_UNIT[unit]
        basis = (row.get("basis") or "").strip().lower() or None
        value = value.quantize(Decimal("0.0001"))
        key = compute_fact_key(entity.entity_id, relation, None, value, stored_unit, period, basis)
        existing = session.scalars(select(Fact).where(Fact.fact_key == key, Fact.version_id == version.version_id)).first()
        if existing is not None:
            report.facts_existing += 1
            report.rows.append(RowResult(idx, symbol, relation, period, True, "already imported"))
            continue
        evidence = Evidence(evidence_id=str(uuid4()), version_id=version.version_id, page=int(row["page"]),
                            quote=row["source_line"].strip(), section_path=f"{relation} ({period})", created_at=now)
        fact = Fact(fact_id=str(uuid4()), subject_entity_id=entity.entity_id, relation_type=relation,
                    value_numeric=value, unit=stored_unit, period=period, basis=basis, status=FactStatus.ACCEPTED,
                    version_id=version.version_id, extraction_run_id=run.run_id, fact_key=key,
                    created_at=now, updated_at=now)
        session.add_all([evidence, fact])
        session.flush()
        session.add(FactEvidence(fact_id=fact.fact_id, evidence_id=evidence.evidence_id))
        report.facts_created += 1
        report.rows.append(RowResult(idx, symbol, relation, period, True))

    if dry_run:
        session.rollback()
    else:
        session.commit()
    return report


REL_TYPES = {"AUDITS", "CEO_OF", "CFO_OF", "COMPANY_SECRETARY_OF", "PROMOTER_OF", "SUBSIDIARY_OF"}
PARTY_TYPES = {"PERSON": EntityType.PERSON, "ORG": EntityType.ORG, "COMPANY": EntityType.COMPANY}


def verify_relationship(row: dict, reports_dir: Path, pages: PageCache) -> tuple[bool, str]:
    relation = (row.get("relation") or "").strip().upper()
    if relation not in REL_TYPES:
        return False, f"unknown relation {relation}"
    if (row.get("party_type") or "").strip().upper() not in PARTY_TYPES:
        return False, "party_type must be PERSON, ORG or COMPANY"
    if not PERIOD_RE.match((row.get("period") or "").strip().upper()):
        return False, "period must look like FY2026"
    pdf = reports_dir / (row.get("file") or "").strip()
    if not pdf.is_file():
        return False, f"file not found: {pdf.name}"
    try:
        page = int(row["page"])
    except (KeyError, ValueError):
        return False, "page is not a number"
    text = pages.text(pdf, page)
    if text is None:
        return False, f"page {page} is outside the PDF"
    name = normalize(row.get("party_name") or "")
    line = normalize(row.get("source_line") or "")
    if not name:
        return False, "party_name is empty"
    if not line or line not in text:
        return False, f"source line is not on page {page}"
    if name not in line:
        return False, "source line does not contain the party name"
    return True, ""


def _company_for_symbol(session: Session, symbol: str) -> tuple[Company, Entity] | None:
    inst = session.scalars(select(Instrument).where(Instrument.symbol == symbol)).first()
    if inst is None:
        return None
    link = session.scalars(
        select(InstrumentEntityLink).where(InstrumentEntityLink.instrument_id == inst.instrument_id)
    ).first()
    entity = session.get(Entity, link.entity_id) if link else None
    if entity is None:
        return None
    company = session.scalars(select(Company).where(Company.cin == entity.cin)).first() if entity.cin else None
    if company is None:
        company = session.scalars(select(Company).where(Company.canonical_name == entity.canonical_name)).first()
    return (company, entity) if company else None


def import_relationships(session: Session, csv_path: Path, reports_dir: Path, dry_run: bool = False) -> Report:
    """Imports relationship rows (party -> company) after checking them against the page."""
    report = Report()
    pages = PageCache()
    now = datetime.now(UTC)
    with open(csv_path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    for idx, row in enumerate(rows, start=2):
        symbol = (row.get("symbol") or "").strip().upper()
        relation = (row.get("relation") or "").strip().upper()
        period = (row.get("period") or "").strip().upper()
        ok, reason = verify_relationship(row, reports_dir, pages)
        found = None
        if ok and not dry_run:
            found = _company_for_symbol(session, symbol)
            if found is None:
                ok, reason = False, f"{symbol} has no registered company; import its figures first"
        if not ok:
            report.rows.append(RowResult(idx, symbol, relation, period, False, reason))
            continue
        if dry_run:
            report.rows.append(RowResult(idx, symbol, relation, period, True))
            continue
        company, company_entity = found
        version, run = _version_for(session, company, reports_dir / row["file"].strip(), now)
        name = re.sub(r"\s+", " ", row["party_name"]).strip()
        ptype = PARTY_TYPES[row["party_type"].strip().upper()]
        party = session.scalars(
            select(Entity)
            .where(func.lower(Entity.canonical_name) == name.lower(), Entity.status != EntityStatus.REJECTED)
            .order_by((Entity.entity_type == ptype).desc())
        ).first()
        if party is None:
            party = Entity(entity_id=str(uuid4()), entity_type=ptype, canonical_name=name,
                           status=EntityStatus.APPROVED, created_at=now)
            session.add(party)
            session.flush()
        key = compute_fact_key(party.entity_id, relation, company_entity.entity_id, None, None, period, None)
        if session.scalars(select(Fact).where(Fact.fact_key == key, Fact.version_id == version.version_id)).first():
            report.facts_existing += 1
            report.rows.append(RowResult(idx, symbol, relation, period, True, "already imported"))
            continue
        role = (row.get("role") or "").strip()
        evidence = Evidence(evidence_id=str(uuid4()), version_id=version.version_id, page=int(row["page"]),
                            quote=row["source_line"].strip(),
                            section_path=f"{relation}: {role}" if role else relation, created_at=now)
        fact = Fact(fact_id=str(uuid4()), subject_entity_id=party.entity_id, relation_type=relation,
                    object_entity_id=company_entity.entity_id, period=period, status=FactStatus.ACCEPTED,
                    version_id=version.version_id, extraction_run_id=run.run_id, fact_key=key,
                    created_at=now, updated_at=now)
        session.add_all([evidence, fact])
        session.flush()
        session.add(FactEvidence(fact_id=fact.fact_id, evidence_id=evidence.evidence_id))
        report.facts_created += 1
        report.rows.append(RowResult(idx, symbol, relation, period, True))
    if dry_run:
        session.rollback()
    else:
        session.commit()
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("csv_path", type=Path, nargs="?")
    parser.add_argument("--relationships", type=Path, default=None, help="Relationship CSV to import instead")
    parser.add_argument("--reports-dir", type=Path, default=Path("../data/raw/annual_reports"))
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

    from app.db.session import sync_session_factory

    with sync_session_factory() as session:
        if args.relationships:
            rep = import_relationships(session, args.relationships, args.reports_dir, dry_run=args.dry_run)
        else:
            rep = import_figures(session, args.csv_path, args.reports_dir, dry_run=args.dry_run)
    ok = [r for r in rep.rows if r.ok]
    print(f"rows: {len(rep.rows)}  verified: {len(ok)}  rejected: {len(rep.rejected)}")
    if not args.dry_run:
        print(f"facts created: {rep.facts_created}  already present: {rep.facts_existing}")
        print(f"companies created: {rep.companies_created}")
        print(f"stock links created: {rep.links_created}")
    for r in rep.rejected:
        print(f"  REJECTED line {r.line_no} {r.symbol} {r.relation} {r.period}: {r.reason}")
    return 1 if rep.rejected else 0


if __name__ == "__main__":
    sys.exit(main())
