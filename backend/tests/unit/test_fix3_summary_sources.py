"""Fix 3: summary source markers resolve to stored values; no generated or external links.

Offline: no LLM calls, no network. Uses in-memory data and the recorded fact-pack fixtures.
"""

from __future__ import annotations

import glob
import json
import re
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.schemas.compare import (
    ComparedInstrumentHeader,
    CompareResponseData,
    ComparisonMetricRow,
    ParameterTier,
    RowStatus,
)
from app.schemas.llm import (
    AudienceBullet,
    FactPack,
    LlmSummaryPayload,
    SimpleTakeaway,
    SummaryBullet,
    SummarySection,
)
from app.schemas.values import ProvenanceClass, QualityFlag, ValueObject
from app.services.llm.fact_pack import build_fact_pack
from app.services.llm.summary_validator import collect_all_texts, scan_urls, validate_summary
from app.services.llm.template_summarizer import TemplateSummarizer
from app.services.market.compare_service import ILLUSTRATIVE_SOURCE, CompareService
from app.services.market.parameters import MetricCategory, ParameterDirection

REPO = Path(__file__).resolve().parents[3]
AS_OF = datetime(2026, 11, 25, tzinfo=timezone.utc)


def _compare() -> CompareResponseData:
    insts = [
        ComparedInstrumentHeader(instrument_id="i1", symbol="AAA", name="Alpha Ltd", sector="Energy",
                                 industry="X", size_bucket="MID", has_filing_evidence=False,
                                 metric_coverage_pct=Decimal("100")),
        ComparedInstrumentHeader(instrument_id="i2", symbol="BBB", name="Beta Ltd", sector="Energy",
                                 industry="X", size_bucket="LARGE", has_filing_evidence=True,
                                 metric_coverage_pct=Decimal("100")),
    ]

    def row(metric_id, label, unit, values):
        return ComparisonMetricRow(
            metric_id=metric_id, category=MetricCategory.VALUATION, tier=ParameterTier.BEGINNER,
            plain_label=label, expert_label=label, direction=ParameterDirection.LOWER_FAVOURABLE,
            unit=unit, row_status=RowStatus.OK, explanation=label, values=values,
        )

    rows = [
        row("last_price", "Last price", "INR", {
            "i1": ValueObject(value=Decimal("100.5"), unit="INR", as_of=AS_OF,
                              source_name="End-of-day price history (to 2026-11-25)",
                              provenance_class=ProvenanceClass.DERIVED),
            "i2": ValueObject(value=Decimal("250"), unit="INR", as_of=AS_OF,
                              source_name="End-of-day price history (to 2026-11-25)",
                              provenance_class=ProvenanceClass.DERIVED),
        }),
        row("net_profit_margin", "Net profit margin", "PERCENT", {
            "i1": ValueObject(value=Decimal("8.0"), unit="PERCENT", period="FY2024", source_name=ILLUSTRATIVE_SOURCE,
                              provenance_class=ProvenanceClass.SYNTHETIC, quality_flags=[QualityFlag.ILLUSTRATIVE]),
            "i2": ValueObject(value=Decimal("12.4"), unit="PERCENT", period="FY2024", source_name="SEBI DRHP",
                              provenance_class=ProvenanceClass.FILING_VERIFIED, evidence_ids=["ev-real-1"]),
        }),
    ]
    return CompareResponseData(instruments=insts, metric_rows=rows, warnings=[])


# ----------------------------------------------------------------------------- value refs
class TestValueRefs:
    def test_every_value_has_a_stored_ref_with_source_details(self):
        pack = build_fact_pack(_compare(), tier="EXPERT")
        assert set(pack.value_refs) == set(pack.value_lookup)
        by_key = {(r["metric_id"], r["instrument_id"]): r for r in pack.value_refs.values()}
        filing = by_key[("net_profit_margin", "i2")]
        assert filing["provenance_class"] == "FILING_VERIFIED"
        assert filing["evidence_ids"] == ["ev-real-1"]
        assert filing["company"] == "Beta Ltd" and filing["metric_name"] == "Net profit margin"
        price = by_key[("last_price", "i1")]
        assert price["as_of"].startswith("2026-11-25")
        assert price["source_name"].startswith("End-of-day price history")

    def test_illustrative_values_never_reach_the_summary(self):
        pack = build_fact_pack(_compare(), tier="EXPERT")
        # Not in the values the LLM sees, nor in marker details
        assert ("net_profit_margin", "i1") not in {(v.metric_id, v.instrument_id) for v in pack.values}
        assert all("ILLUSTRATIVE" not in r["quality_flags"] for r in pack.value_refs.values())
        assert all(r["provenance_class"] != "SYNTHETIC" for r in pack.value_refs.values())
        # Reported honestly as a gap instead
        assert any("no real data source is connected" in g and "(for Alpha Ltd)" in g for g in pack.data_gaps)
        # Template text never quotes the placeholder number
        payload = TemplateSummarizer().generate(pack)
        assert not any("8.0 percent" in t or "8.0%" in t for t in collect_all_texts(payload) if "not available" not in t)

    def test_row_leader_dropped_when_a_value_is_illustrative(self):
        comp = _compare()
        from app.schemas.compare import MetricLeaderInfo
        comp.metric_rows[1].leader = MetricLeaderInfo(status="LEADER", instrument_id="i2", label="Highest", note="")
        pack = build_fact_pack(comp, tier="EXPERT")
        assert all(lead["metric_id"] != "net_profit_margin" for lead in pack.leaders)

    def test_lead_sentence_only_claims_what_real_data_supports(self):
        comp = _compare()
        comp.metric_rows = comp.metric_rows[:1]  # only real price data
        pack = build_fact_pack(comp, tier="BEGINNER")
        lead = pack.simple_summary.get("lead_sentence", "")
        assert "share-price history" in lead
        assert "valuation" not in lead and "profit" not in lead

    def test_refs_are_not_sent_to_the_llm_or_cache_key(self):
        pack = build_fact_pack(_compare())
        assert "value_refs" not in pack.model_dump()
        assert "source_name" not in json.dumps(pack.model_dump(), default=str)

    def test_template_markers_all_resolve(self):
        pack = build_fact_pack(_compare(), tier="EXPERT")
        payload = TemplateSummarizer().generate(pack)
        cited = {v for s in payload.sections for b in s.bullets for v in b.value_ids}
        cited |= {v for t in payload.simple_takeaways for v in t.value_ids}
        assert cited, "template should cite at least one value"
        assert cited <= set(pack.value_refs)


# ----------------------------------------------------------------------------- grouped data gaps
def _bank_compare() -> CompareResponseData:
    insts = [
        ComparedInstrumentHeader(instrument_id=i, symbol=s, name=n, sector="Financial Services", industry="Banks",
                                 size_bucket="LARGE", has_filing_evidence=False, metric_coverage_pct=Decimal("50"))
        for i, s, n in (("b1", "SBIN", "State Bank of India"), ("b2", "AXISBANK", "Axis Bank Ltd."))
    ]

    def row(metric_id, label, values):
        return ComparisonMetricRow(
            metric_id=metric_id, category=MetricCategory.VALUATION, tier=ParameterTier.EXPERT, plain_label=label,
            expert_label=label, direction=ParameterDirection.NEUTRAL, unit="PERCENT", row_status=RowStatus.OK,
            explanation=label, values=values,
        )

    lender = lambda: ValueObject(value=None, source_name="Not applicable for lenders",  # noqa: E731
                                 provenance_class=ProvenanceClass.PROVIDER_REPORTED,
                                 quality_flags=[QualityFlag.NOT_COMPARABLE_FINANCIAL_SECTOR])
    illus = lambda v: ValueObject(value=Decimal(v), unit="PERCENT", source_name=ILLUSTRATIVE_SOURCE,  # noqa: E731
                                  provenance_class=ProvenanceClass.SYNTHETIC, quality_flags=[QualityFlag.ILLUSTRATIVE])
    real = lambda v: ValueObject(value=Decimal(v), unit="PERCENT", as_of=AS_OF, source_name="End-of-day price history",  # noqa: E731
                                 provenance_class=ProvenanceClass.DERIVED)
    placeholders = ["Market Capitalization", "Trailing P/E Ratio", "Dividend Yield", "Net Profit Margin",
                    "Revenue Growth", "Promoter Stake", "Price-to-Book"]
    rows = [row("return_1y", "1-Year Return", {"b1": real("12.0"), "b2": real("8.0")}),
            row("ev_to_ebitda", "Enterprise Value to EBITDA", {"b1": lender(), "b2": lender()}),
            row("interest_coverage", "EBIT / Finance Costs", {"b1": lender(), "b2": lender()}),
            row("debt_to_equity", "Debt-to-Equity", {"b1": lender(), "b2": lender()}),
            row("cagr_3y", "3-Year CAGR", {"b1": real("10.0"), "b2": ValueObject(
                value=None, source_name="End-of-day price history", provenance_class=ProvenanceClass.DERIVED,
                quality_flags=[QualityFlag.LOW_HISTORY])})]
    rows += [row(f"m{i}", lbl, {"b1": illus("5"), "b2": illus("6")}) for i, lbl in enumerate(placeholders)]
    return CompareResponseData(instruments=insts, metric_rows=rows, warnings=[])


class TestGroupedDataGaps:
    def test_banks_get_a_few_grouped_sentences(self):
        gaps = build_fact_pack(_bank_compare(), tier="EXPERT").data_gaps
        assert len(gaps) == 3, gaps
        lender = [g for g in gaps if g.startswith("Not applicable for banks and lenders")]
        assert len(lender) == 1
        assert "Enterprise Value to EBITDA" in lender[0] and "EBIT / Finance Costs" in lender[0]
        assert not any("missing" in g.lower() and "EBITDA" in g for g in gaps)
        no_src = [g for g in gaps if "no real data source is connected" in g]
        assert len(no_src) == 1 and no_src[0].endswith("and others.") and "(for" not in no_src[0]
        assert "Not enough data for Axis Bank Ltd.: 3-Year CAGR." in gaps

    def test_no_double_full_stop_after_ltd(self):
        simple = build_fact_pack(_bank_compare(), tier="BEGINNER").simple_summary
        texts = [simple.get("lead_sentence", "")] + [t["text"] for t in simple.get("takeaways", [])]
        assert any("Axis Bank Ltd." in t for t in texts)
        assert not any(t.endswith("..") for t in texts), texts

    def test_template_gap_section_is_clean(self):
        pack = build_fact_pack(_bank_compare(), tier="EXPERT")
        payload = TemplateSummarizer().generate(pack)
        sec = next(s for s in payload.sections if s.key == "not_available_or_applicable")
        texts = [b.text for b in sec.bullets]
        assert texts == pack.data_gaps
        assert not any("Parameter variance" in t or t.endswith("..") for t in texts)


# ----------------------------------------------------------------------------- validator
def _payload(text: str) -> LlmSummaryPayload:
    return LlmSummaryPayload(
        sections=[SummarySection(key="headline", title="Headline", bullets=[SummaryBullet(text=text)])],
        beginner_summary=[AudienceBullet(text="Plain sentence.")],
        simple_takeaways=[SimpleTakeaway(text="Plain takeaway.")],
    )


class TestValidatorRejectsLinks:
    @pytest.mark.parametrize(
        "text",
        [
            "See https://www.nseindia.com/get-quotes for details.",
            "Read more at http://example.com.",
            "Visit www.moneycontrol.com for the latest price.",
            "Source: [NSE quote](nseindia)",
            "Data comes from the http feed.",
        ],
    )
    def test_links_fail_validation(self, text):
        pack = build_fact_pack(_compare())
        check = validate_summary(_payload(text), pack)
        assert not check.passed
        assert any("Links or URLs are not allowed" in e for e in check.errors)

    def test_link_in_takeaway_or_question_is_caught(self):
        pack = build_fact_pack(_compare())
        payload = _payload("Plain headline.")
        payload.suggested_questions = ["What is on https://x.y?"]
        assert any("Links or URLs" in e for e in validate_summary(payload, pack).errors)

    def test_plain_text_has_no_link_error(self):
        pack = build_fact_pack(_compare())
        check = validate_summary(_payload("Alpha trades at 3.5x book; growth was 12 percent."), pack)
        assert not any("Links or URLs" in e for e in check.errors)

    def test_template_never_produces_links_on_recorded_fact_packs(self):
        files = sorted(glob.glob(str(REPO / "eval" / "fixtures" / "fact_packs" / "*.json")))
        assert files
        for f in files:
            pack = FactPack.model_validate(json.loads(Path(f).read_text(encoding="utf-8")))
            payload = TemplateSummarizer().generate(pack)
            hits = [h for t in collect_all_texts(payload) for h in scan_urls(t)]
            assert hits == [], f"{Path(f).name}: {hits}"


# ----------------------------------------------------------------------------- verification guard
class TestFilingVerifiedGuard:
    @pytest.fixture
    def service(self):
        from app.models.filings import DocumentVersion  # noqa: F401  (ensure tables registered)
        from app.models.validation import Evidence

        engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(engine)
        session = sessionmaker(bind=engine)()
        session.add(Evidence(evidence_id="ev-exists", version_id="v1", page=3, quote="Net margin 12.4%"))
        session.flush()
        return CompareService(session)

    def _vo(self, ids):
        return ValueObject(value=Decimal("12.4"), unit="PERCENT", source_name="SEBI DRHP Filing",
                           provenance_class=ProvenanceClass.FILING_VERIFIED, evidence_ids=ids)

    def test_missing_evidence_is_not_verified(self, service):
        vo = service._guard_filing_verified(self._vo(["ev-premier-drhp-p44"]))
        assert vo.provenance_class == ProvenanceClass.SYNTHETIC
        assert vo.evidence_ids == [] and QualityFlag.ILLUSTRATIVE in vo.quality_flags
        assert vo.source_name == ILLUSTRATIVE_SOURCE

    def test_no_evidence_ids_is_not_verified(self, service):
        assert service._guard_filing_verified(self._vo([])).provenance_class == ProvenanceClass.SYNTHETIC

    def test_existing_evidence_stays_verified(self, service):
        vo = service._guard_filing_verified(self._vo(["ev-exists"]))
        assert vo.provenance_class == ProvenanceClass.FILING_VERIFIED and vo.evidence_ids == ["ev-exists"]

    def test_no_hardcoded_evidence_ids_in_compare_service(self):
        src = (REPO / "backend" / "app" / "services" / "market" / "compare_service.py").read_text(encoding="utf-8")
        assert not re.search(r"ev-[a-z]+-drhp-p\d+", src)


# ----------------------------------------------------------------------------- link guard
GUARDED = [
    "frontend/src/components/domain/CompareSummaryPanel.tsx",
    "frontend/src/components/domain/AtAGlanceSection.tsx",
    "frontend/src/components/domain/ComparisonTable.tsx",
    "frontend/src/components/domain/EvidenceModal.tsx",
    "frontend/src/components/domain/ValueSourcePopover.tsx",
]
FORBIDDEN = {
    "absolute URL": re.compile(r"https?://"),
    "new-tab link": re.compile(r"target=\{?[\"']_blank"),
    "window.open": re.compile(r"window\.open"),
    "external-link icon": re.compile(r"\bExternalLink\b"),
}


def test_summary_components_contain_no_external_links():
    """Fails if an external link, new-tab link, window.open or external-link icon is added again."""
    problems = []
    for rel in GUARDED:
        text = (REPO / rel).read_text(encoding="utf-8")
        for name, pat in FORBIDDEN.items():
            for m in pat.finditer(text):
                line = text.count("\n", 0, m.start()) + 1
                problems.append(f"{rel}:{line}: {name}")
    assert problems == [], "\n".join(problems)
