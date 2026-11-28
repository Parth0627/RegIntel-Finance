"""Compare shows only real values: prices, verified filing figures, or "Not available yet".

Guards against the old behaviour where unsourced metrics were made up from the stock symbol.
"""

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.models.entities import Entity, EntityStatus, EntityType
from app.models.extraction import ExtractionRun, ExtractionRunStatus
from app.models.filings import Company, Document, DocumentVersion, DocumentVersionStatus, FilingType
from app.models.instruments import Instrument, InstrumentEntityLink
from app.models.market import PriceBar
from app.models.validation import Evidence, Fact, FactEvidence, FactStatus
from app.schemas.compare import CompareRequest, ParameterTier
from app.schemas.values import ProvenanceClass, QualityFlag
from app.services.market.compare_service import NOT_AVAILABLE_SOURCE, CompareService
from app.services.market.parameters import METRIC_REGISTRY
from app.services.market.real_prices import Series, beta_vs, max_drawdown

NOW = datetime(2026, 11, 25, tzinfo=timezone.utc)


def weekdays(n: int, end: date = date(2026, 11, 25)) -> list[date]:
    out, d = [], end
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d)
        d -= timedelta(days=1)
    return sorted(out)


def series(closes: list[float]) -> Series:
    days = weekdays(len(closes))
    return Series([(d, c, 100) for d, c in zip(days, closes)])


# ----------------------------------------------------------------------------- price maths
def test_beta_of_stock_moving_twice_the_index_is_two():
    idx = [100.0]
    stock = [100.0]
    for i in range(1, 120):
        r = 0.01 if i % 2 else -0.008
        idx.append(idx[-1] * (1 + r))
        stock.append(stock[-1] * (1 + 2 * r))
    assert beta_vs(series(stock), series(idx)) == Decimal("2.0")


def test_beta_needs_enough_common_days():
    assert beta_vs(series([100.0] * 30), series([100.0] * 30)) is None


def test_max_drawdown_is_worst_peak_to_trough_fall():
    n = 3 * 260
    closes = [100.0] * n
    closes[200] = 200.0
    closes[300] = 50.0  # 75% below the 200 peak
    assert max_drawdown(series(closes), 3) == Decimal("75.0")


def test_max_drawdown_needs_three_years_of_history():
    assert max_drawdown(series([100.0, 90.0] * 100), 3) is None


# ----------------------------------------------------------------------------- compare service
@pytest.fixture
def session():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine, expire_on_commit=False)()
    s.add_all([
        Instrument(instrument_id="i-waa", symbol="WAAREEENER", name="Waaree Energies Limited",
                   isin="", exchange="NSE", sector="Capital Goods"),
        Instrument(instrument_id="i-bank", symbol="HDFCBANK", name="HDFC Bank Ltd.",
                   isin="", exchange="NSE", sector="Financial Services"),
        Instrument(instrument_id="i-nifty", symbol="NIFTY 50", name="NIFTY 50 Index", isin="", exchange="NSE"),
        Company(company_id="c-waa", canonical_name="Waaree Energies Limited", cin="U1", created_at=NOW),
        Entity(entity_id="e-waa", entity_type=EntityType.COMPANY, canonical_name="Waaree Energies Limited",
               cin="U1", status=EntityStatus.APPROVED, created_at=NOW),
        InstrumentEntityLink(instrument_id="i-waa", entity_id="e-waa"),
        Document(document_id="d-1", company_id="c-waa", filing_type=FilingType.DRHP, title="DRHP",
                 source_url="local", created_at=NOW),
        DocumentVersion(version_id="v-1", document_id="d-1", sha256="x" * 64, storage_ref="local",
                        byte_size=1, status=DocumentVersionStatus.PARSED, ingested_at=NOW),
        Evidence(evidence_id="ev-rev", version_id="v-1", page=210, quote="Revenue from operations 11,398.33",
                 created_at=NOW),
        Evidence(evidence_id="ev-pat", version_id="v-1", page=211, quote="Profit for the year 1,274.38",
                 created_at=NOW),
        ExtractionRun(run_id="run-1", version_id="v-1", model_id="annual_report_import", prompt_version="v1",
                      status=ExtractionRunStatus.COMPLETED, started_at=NOW),
    ])
    for fid, rel, val, ev in [("f-rev", "REVENUE_FROM_OPERATIONS", "11398.33", "ev-rev"),
                              ("f-pat", "PAT_NET_PROFIT", "1274.38", "ev-pat")]:
        s.add(Fact(fact_id=fid, subject_entity_id="e-waa", relation_type=rel, value_numeric=Decimal(val),
                   unit="INR Crore", period="FY2024", basis="consolidated", status=FactStatus.ACCEPTED,
                   version_id="v-1", fact_key=fid, extraction_run_id="run-1", created_at=NOW, updated_at=NOW))
        s.add(FactEvidence(fact_id=fid, evidence_id=ev))
    days = weekdays(300)
    for i, d in enumerate(days):
        r = 1 + (0.01 if i % 2 else -0.008)
        for inst, base in (("i-waa", 100.0), ("i-bank", 50.0), ("i-nifty", 1000.0)):
            c = Decimal(str(round(base * (r ** (i % 7)), 2)))
            s.add(PriceBar(instrument_id=inst, trade_date=d, open=c, high=c, low=c, close=c, volume=10,
                           adjusted=True, source="yfinance"))
    s.commit()
    return s


def compare(session):
    res = CompareService(session).compare(
        CompareRequest(instrument_ids=["i-waa", "i-bank"], tier=ParameterTier.EXPERT)
    )
    return {row.metric_id: row for row in res.metric_rows}


def test_no_metric_is_ever_made_up(session):
    rows = compare(session)
    assert set(rows) == {m.metric_id for m in METRIC_REGISTRY}
    for row in rows.values():
        for vo in row.values.values():
            assert vo.provenance_class != ProvenanceClass.SYNTHETIC, row.metric_id
            assert QualityFlag.ILLUSTRATIVE not in vo.quality_flags, row.metric_id
            if vo.value is not None:
                assert vo.source_name != NOT_AVAILABLE_SOURCE


def test_unsourced_metrics_say_not_available_yet(session):
    rows = compare(session)
    for metric_id in ("market_cap", "pe_trailing", "dividend_yield", "promoter_holding"):
        for vo in rows[metric_id].values.values():
            assert vo.value is None
            assert vo.source_name == NOT_AVAILABLE_SOURCE
            assert QualityFlag.NOT_YET_SOURCED in vo.quality_flags


def test_filing_figures_are_verified_with_evidence(session):
    rows = compare(session)
    rev = rows["revenue_fy"].values["i-waa"]
    assert rev.value == Decimal("11398.33")
    assert rev.provenance_class == ProvenanceClass.FILING_VERIFIED
    assert rev.evidence_ids == ["ev-rev"]
    assert rev.period == "FY2024" and rev.source_name.startswith("DRHP")
    pat = rows["net_profit_fy"].values["i-waa"]
    assert pat.value == Decimal("1274.38") and pat.evidence_ids == ["ev-pat"]


def test_facts_without_a_recorded_import_run_are_labelled_page_not_checked(session):
    # Like the original seeded offer-document facts: no extraction run behind them
    session.query(Fact).update({Fact.extraction_run_id: None})
    session.commit()
    rev = compare(session)["revenue_fy"].values["i-waa"]
    assert rev.value == Decimal("11398.33")
    assert rev.provenance_class == ProvenanceClass.CSV_IMPORTED
    assert rev.evidence_ids == []
    assert "page not checked" in rev.source_name


def test_net_margin_is_calculated_from_the_filing_figures(session):
    margin = compare(session)["net_profit_margin"].values["i-waa"]
    assert margin.value == Decimal("11.2")  # 1274.38 / 11398.33
    assert margin.provenance_class == ProvenanceClass.DERIVED
    assert margin.input_value_ids == ["f-rev", "f-pat"]
    assert margin.period == "FY2024"


def test_stock_without_filings_gets_not_available_for_filing_metrics(session):
    rows = compare(session)
    for metric_id in ("revenue_fy", "net_profit_fy", "net_profit_margin"):
        vo = rows[metric_id].values["i-bank"]
        assert vo.value is None and QualityFlag.NOT_YET_SOURCED in vo.quality_flags


def test_beta_and_drawdown_come_from_real_prices(session):
    rows = compare(session)
    beta = rows["beta_nifty"].values["i-waa"]
    assert beta.value is not None and beta.provenance_class == ProvenanceClass.DERIVED
    # Only ~14 months of history in the fixture: 3-year drawdown is honestly unavailable
    dd = rows["max_drawdown_3y"].values["i-waa"]
    assert dd.value is None and QualityFlag.LOW_HISTORY in dd.quality_flags


def test_shareholding_is_not_made_up(session):
    res = CompareService(session).get_compare_shareholding(["i-waa", "i-bank"])
    assert res.notice and "not connected yet" in res.notice
    for item in res.items:
        for vo in (item.promoter_pct, item.fii_pct, item.dii_pct, item.public_pct, item.pledged_pct):
            assert vo.value is None
            assert vo.source_name == NOT_AVAILABLE_SOURCE
            assert "NSE" not in vo.source_name


def test_shareholding_uses_any_reported_holding_even_without_promoter(session):
    # Banks such as HDFC Bank report FII holding but have no promoter
    session.add(Fact(fact_id="f-fii", subject_entity_id="e-waa", relation_type="FII_HOLDING_PCT",
                     value_numeric=Decimal("38.16"), unit="%", period="FY2026", status=FactStatus.ACCEPTED,
                     version_id="v-1", fact_key="f-fii", extraction_run_id="run-1", created_at=NOW, updated_at=NOW))
    session.commit()
    item = {i.symbol: i for i in CompareService(session).get_compare_shareholding(["i-waa", "i-bank"]).items}["WAAREEENER"]
    assert item.fii_pct.value == Decimal("38.16")
    assert item.fii_pct.provenance_class == ProvenanceClass.FILING_VERIFIED
    assert item.promoter_pct.value is None
    assert item.quarter_end == "2026-03-31"


def test_hidden_company_is_left_out_of_compare_and_badges(session):
    from app.models.instruments import Instrument as Inst
    from app.scripts.set_company_active import set_active
    from app.services.market.coverage import build_coverage

    assert set_active(session, ["Waaree Energies Limited"], False, "No valid annual report on file") == []
    rows = compare(session)
    for metric_id in ("revenue_fy", "net_profit_fy", "net_profit_margin"):
        vo = rows[metric_id].values["i-waa"]
        assert vo.value is None and QualityFlag.NOT_YET_SOURCED in vo.quality_flags
    cov = build_coverage(session, [session.get(Inst, "i-waa")])["i-waa"]
    assert cov.registry_company is None and not cov.has_filing_data

    # Restoring brings the figures back; nothing was deleted
    session.expire_all()
    assert set_active(session, ["Waaree Energies Limited"], True) == []
    assert compare(session)["revenue_fy"].values["i-waa"].value == Decimal("11398.33")


def test_set_active_reports_unknown_names(session):
    from app.scripts.set_company_active import set_active

    assert set_active(session, ["No Such Company Ltd"], False) == ["No Such Company Ltd"]
