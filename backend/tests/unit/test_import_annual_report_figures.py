"""Annual report importer: a figure is imported only if the number and its line are on the cited page."""

import csv
from datetime import UTC, datetime
from decimal import Decimal

import pymupdf
import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.models.extraction import ExtractionRun
from app.models.filings import Company, Document, FilingType
from app.models.instruments import Instrument, InstrumentEntityLink
from app.models.validation import Evidence, Fact, FactEvidence
from app.scripts import import_annual_report_figures as imp

HEADER = ["symbol", "company_name", "cin", "file", "basis", "unit", "relation", "period",
          "value_as_printed", "page", "source_line"]


@pytest.fixture
def reports(tmp_path):
    doc = pymupdf.open()
    doc.new_page()  # page 1: cover
    p2 = doc.new_page()
    p2.insert_text((50, 80), "Consolidated Statement of Profit and Loss (Rs crore)")
    p2.insert_text((50, 110), "Revenue from operations 12 2,67,021 2,55,324")
    p2.insert_text((50, 130), "Profit for the year 49,210 48,553")
    p2.insert_text((50, 150), "Basic EPS (Rs) 136.01 134.19")
    p3 = doc.new_page()
    p3.insert_text((50, 80), "Promoter and Promoter Group 71.77")
    doc.save(tmp_path / "Test Co.pdf")
    return tmp_path


@pytest.fixture
def session(monkeypatch):
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine, expire_on_commit=False)()
    s.add(Instrument(instrument_id="i-tcs", symbol="TCS", name="Tata Consultancy Services Ltd.",
                     isin="INE467B01029", exchange="NSE", sector="Information Technology"))
    s.commit()
    monkeypatch.setattr(imp, "_link_storage", lambda pdf, sha: f"raw/annual_reports/{sha[:12]}_{pdf.name}")
    return s


def write_csv(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=HEADER)
        w.writeheader()
        for r in rows:
            w.writerow({**{"symbol": "TCS", "company_name": "Tata Consultancy Services Limited",
                           "cin": "L22210MH1995PLC084781", "file": "Test Co.pdf", "basis": "consolidated"}, **r})
    return path


GOOD = [
    {"unit": "crore", "relation": "REVENUE_FROM_OPERATIONS", "period": "FY2026", "value_as_printed": "2,67,021",
     "page": "2", "source_line": "Revenue from operations 12 2,67,021 2,55,324"},
    {"unit": "crore", "relation": "REVENUE_FROM_OPERATIONS", "period": "FY2025", "value_as_printed": "2,55,324",
     "page": "2", "source_line": "Revenue from operations 12 2,67,021 2,55,324"},
    {"unit": "rupees", "relation": "EPS_BASIC", "period": "FY2026", "value_as_printed": "136.01",
     "page": "2", "source_line": "Basic EPS (Rs) 136.01 134.19"},
    {"unit": "percent", "relation": "PROMOTER_HOLDING_PCT", "period": "FY2026", "value_as_printed": "71.77",
     "page": "3", "source_line": "Promoter and Promoter Group 71.77"},
]


def test_verified_rows_become_facts_with_page_evidence(session, reports, tmp_path):
    rep = imp.import_figures(session, write_csv(tmp_path / "f.csv", GOOD), reports)
    assert not rep.rejected and rep.facts_created == 4
    assert rep.companies_created == ["Tata Consultancy Services Limited"]
    assert rep.links_created == ["TCS"]

    facts = {(f.relation_type, f.period): f for f in session.scalars(select(Fact))}
    rev = facts[("REVENUE_FROM_OPERATIONS", "FY2026")]
    assert rev.value_numeric == Decimal("267021") and rev.unit == "INR Crore" and rev.basis == "consolidated"
    assert facts[("EPS_BASIC", "FY2026")].unit == "INR"
    assert facts[("PROMOTER_HOLDING_PCT", "FY2026")].unit == "%"

    run = session.get(ExtractionRun, rev.extraction_run_id)
    assert run is not None and run.model_id == imp.IMPORT_MODEL_ID
    ev_id = session.scalar(select(FactEvidence.evidence_id).where(FactEvidence.fact_id == rev.fact_id))
    ev = session.get(Evidence, ev_id)
    assert ev.page == 2 and "2,67,021" in ev.quote
    doc = session.scalars(select(Document)).one()
    assert doc.filing_type == FilingType.ANNUAL_REPORT
    assert session.scalars(select(InstrumentEntityLink)).one().instrument_id == "i-tcs"
    assert session.scalars(select(Company)).one().sector_group == "IT and technology"


def test_running_again_adds_nothing(session, reports, tmp_path):
    path = write_csv(tmp_path / "f.csv", GOOD)
    imp.import_figures(session, path, reports)
    rep = imp.import_figures(session, path, reports)
    assert rep.facts_created == 0 and rep.facts_existing == 4
    assert session.scalar(select(func.count()).select_from(Fact)) == 4
    assert session.scalar(select(func.count()).select_from(Company)) == 1


@pytest.mark.parametrize(
    "change, reason",
    [
        ({"page": "3"}, "is not on page 3"),
        ({"value_as_printed": "2,67,012", "source_line": "Revenue from operations 12 2,67,012 2,55,324"}, "is not on page"),
        ({"source_line": "Revenue from operations 2,67,021"}, "source line is not on page"),
        ({"source_line": "Profit for the year 49,210 48,553"}, "does not contain the value"),
        ({"unit": "percent"}, "not allowed"),
        ({"period": "2026"}, "period must look like"),
        ({"file": "Missing.pdf"}, "file not found"),
        ({"page": "9"}, "outside the PDF"),
    ],
)
def test_rows_that_do_not_match_the_page_are_rejected(session, reports, tmp_path, change, reason):
    rep = imp.import_figures(session, write_csv(tmp_path / "f.csv", [{**GOOD[0], **change}]), reports)
    assert rep.facts_created == 0
    assert len(rep.rejected) == 1 and reason in rep.rejected[0].reason
    assert session.scalar(select(func.count()).select_from(Fact)) == 0


def test_amounts_are_converted_to_crore(session, reports, tmp_path):
    row = {**GOOD[0], "unit": "million"}
    imp.import_figures(session, write_csv(tmp_path / "f.csv", [row]), reports)
    assert session.scalars(select(Fact)).one().value_numeric == Decimal("26702.1")


def test_bracketed_values_are_negative():
    assert imp.parse_printed("(10.86)") == Decimal("-10.86")
    assert imp.parse_printed("2,67,021") == Decimal("267021")


def test_dry_run_writes_nothing(session, reports, tmp_path):
    rep = imp.import_figures(session, write_csv(tmp_path / "f.csv", GOOD), reports, dry_run=True)
    assert len([r for r in rep.rows if r.ok]) == 4
    assert session.scalar(select(func.count()).select_from(Fact)) == 0
    assert session.scalar(select(func.count()).select_from(Company)) == 0


REL_HEADER = ["symbol", "file", "relation", "party_name", "party_type", "role", "period", "page", "source_line"]


def write_rel_csv(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=REL_HEADER)
        w.writeheader()
        for r in rows:
            w.writerow({**{"symbol": "TCS", "file": "Test Co.pdf", "period": "FY2026", "page": "3"}, **r})
    return path


@pytest.fixture
def reports_with_signatures(reports):
    doc = pymupdf.open(reports / "Test Co.pdf")
    p = doc[2]
    p.insert_text((50, 110), "For B S R & Co. LLP Chartered Accountants")
    p.insert_text((50, 130), "K Krithivasan\x08 CEO and Managing Director")
    doc.saveIncr()
    return reports


def test_relationship_rows_link_people_and_firms_to_the_company(session, reports_with_signatures, tmp_path):
    imp.import_figures(session, write_csv(tmp_path / "f.csv", GOOD), reports_with_signatures)
    rows = [
        {"relation": "AUDITS", "party_name": "B S R & Co. LLP", "party_type": "ORG", "role": "Statutory auditor",
         "source_line": "For B S R & Co. LLP Chartered Accountants"},
        # The PDF has a control character after the name; it is treated as a space
        {"relation": "CEO_OF", "party_name": "K Krithivasan", "party_type": "PERSON", "role": "CEO and MD",
         "source_line": "K Krithivasan CEO and Managing Director"},
    ]
    rep = imp.import_relationships(session, write_rel_csv(tmp_path / "r.csv", rows), reports_with_signatures)
    assert not rep.rejected and rep.facts_created == 2
    company_entity = session.scalars(select(InstrumentEntityLink)).one().entity_id
    rels = {f.relation_type: f for f in session.scalars(select(Fact).where(Fact.object_entity_id.is_not(None)))}
    assert set(rels) == {"AUDITS", "CEO_OF"}
    assert all(f.object_entity_id == company_entity for f in rels.values())
    ev = session.get(Evidence, session.scalar(select(FactEvidence.evidence_id).where(FactEvidence.fact_id == rels["CEO_OF"].fact_id)))
    assert ev.page == 3 and ev.section_path == "CEO_OF: CEO and MD"
    again = imp.import_relationships(session, write_rel_csv(tmp_path / "r.csv", rows), reports_with_signatures)
    assert again.facts_created == 0 and again.facts_existing == 2


@pytest.mark.parametrize(
    "change, reason",
    [
        ({"party_name": "Someone Else"}, "does not contain the party name"),
        ({"source_line": "For Deloitte Haskins & Sells LLP", "party_name": "Deloitte Haskins & Sells LLP"}, "not on page"),
        ({"relation": "MARRIED_TO"}, "unknown relation"),
        ({"party_type": "ALIEN"}, "party_type"),
    ],
)
def test_relationship_rows_that_do_not_match_are_rejected(session, reports_with_signatures, tmp_path, change, reason):
    imp.import_figures(session, write_csv(tmp_path / "f.csv", GOOD), reports_with_signatures)
    row = {"relation": "AUDITS", "party_name": "B S R & Co. LLP", "party_type": "ORG", "role": "auditor",
           "source_line": "For B S R & Co. LLP Chartered Accountants", **change}
    rep = imp.import_relationships(session, write_rel_csv(tmp_path / "r.csv", [row]), reports_with_signatures)
    assert rep.facts_created == 0 and reason in rep.rejected[0].reason


def test_normalize_treats_control_characters_as_spaces():
    assert imp.normalize("Whole\x03Time\x03Director") == "whole time director"
    assert imp.normalize("S. PURI\x08 Chairman") == "s. puri chairman"
