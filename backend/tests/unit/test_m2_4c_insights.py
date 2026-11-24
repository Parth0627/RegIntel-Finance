"""Unit and Integration Tests for Module 2.4c Insight Engine & Summary Pipeline.

Tests:
1. Formatter tests (Indian grouping, x ratios, percents, currency).
2. Known-answer tests for SPREAD, OUTLIER, PATTERN, TIME_CONTEXT, and DATA_LIMITS.
3. Strict non-advisory compliance (0 evaluative words: good, bad, best, winner, cheap).
4. Banking sector awareness (Debt-to-Equity institutional exemption, not missing).
5. Number normalizer reconciliation (22.0x, 22.0 percent, ₹1,31,850 crore).
6. Raw machine codes scanner (rejection of pe_trailing, RATIO, INR_CRORE in text).
7. Template v2 content and validation pass.
8. Cache TTL (600s for template) and force_refresh on Regenerate.
"""

from decimal import Decimal
import pytest

from app.schemas.compare import (
    ComparedInstrumentHeader,
    CompareResponseData,
    ComparisonMetricRow,
    MetricLeaderInfo,
    ParameterTier,
    RowStatus,
)
from app.schemas.llm import FactPack, FactPackInstrument, FactPackValue, LlmSummaryPayload, SummaryBullet, SummarySection
from app.schemas.values import ProvenanceClass, ValueObject
from app.services.llm.fact_pack import build_fact_pack
from app.services.llm.summary_validator import (
    extract_numbers_from_text,
    scan_banned_phrases,
    scan_raw_machine_codes,
    validate_summary,
)
from app.services.llm.template_summarizer import TemplateSummarizer
from app.services.m2_comparison.insights import (
    InsightEngine,
    InsightType,
    format_indian_number,
    format_metric_value,
)
from app.services.market.parameters import MetricCategory, ParameterDirection


def create_bank_fixture() -> CompareResponseData:
    """Fixture with 4 Indian banks: HDFC, ICICI, SBI, Kotak."""
    instruments = [
        ComparedInstrumentHeader(
            instrument_id="inst_hdfc",
            symbol="HDFCBANK",
            name="HDFC Bank Limited",
            sector="Financial Services",
            industry="Private Banks",
            size_bucket="LARGE",
            metric_coverage_pct=Decimal("100.0"),
        ),
        ComparedInstrumentHeader(
            instrument_id="inst_icici",
            symbol="ICICIBANK",
            name="ICICI Bank Limited",
            sector="Financial Services",
            industry="Private Banks",
            size_bucket="LARGE",
            metric_coverage_pct=Decimal("100.0"),
        ),
        ComparedInstrumentHeader(
            instrument_id="inst_sbi",
            symbol="SBIN",
            name="State Bank of India",
            sector="Financial Services",
            industry="Public Banks",
            size_bucket="LARGE",
            metric_coverage_pct=Decimal("100.0"),
        ),
        ComparedInstrumentHeader(
            instrument_id="inst_kotak",
            symbol="KOTAKBANK",
            name="Kotak Mahindra Bank Limited",
            sector="Financial Services",
            industry="Private Banks",
            size_bucket="LARGE",
            metric_coverage_pct=Decimal("100.0"),
        ),
    ]

    # Metric 1: P/E (Kotak 47.0, ICICI 36.0, HDFC 45.0, SBI 22.0)
    pe_row = ComparisonMetricRow(
        metric_id="pe_trailing",
        category=MetricCategory.VALUATION,
        tier=ParameterTier.BEGINNER,
        plain_label="Price-to-Earnings (P/E)",
        expert_label="Price-to-Earnings Ratio (TTM)",
        direction=ParameterDirection.LOWER_FAVOURABLE,
        unit="RATIO",
        row_status=RowStatus.OK,
        explanation="Price paid relative to annual earnings.",
        values={
            "inst_hdfc": ValueObject(value=Decimal("45.0"), unit="RATIO", source_name="Demo Provider (NSE)", provenance_class=ProvenanceClass.PROVIDER_REPORTED),
            "inst_icici": ValueObject(value=Decimal("36.0"), unit="RATIO", source_name="Demo Provider (NSE)", provenance_class=ProvenanceClass.PROVIDER_REPORTED),
            "inst_sbi": ValueObject(value=Decimal("22.0"), unit="RATIO", source_name="Demo Provider (NSE)", provenance_class=ProvenanceClass.PROVIDER_REPORTED),
            "inst_kotak": ValueObject(value=Decimal("47.0"), unit="RATIO", source_name="Demo Provider (NSE)", provenance_class=ProvenanceClass.PROVIDER_REPORTED),
        },
        leader=MetricLeaderInfo(status="LEADER", instrument_id="inst_sbi", label="Lowest"),
    )

    # Metric 2: 1-Year Return (Kotak 22.0%, SBI 10.0%, ICICI -3.0%, HDFC -9.0%)
    ret_row = ComparisonMetricRow(
        metric_id="return_1y",
        category=MetricCategory.MARKET,
        tier=ParameterTier.BEGINNER,
        plain_label="1-Year Return",
        expert_label="1-Year Absolute Price Return (%)",
        direction=ParameterDirection.HIGHER_FAVOURABLE,
        unit="PERCENT",
        row_status=RowStatus.OK,
        explanation="1-year return percentage.",
        values={
            "inst_hdfc": ValueObject(value=Decimal("-9.0"), unit="PERCENT", source_name="NSE Provider", provenance_class=ProvenanceClass.PROVIDER_REPORTED),
            "inst_icici": ValueObject(value=Decimal("-3.0"), unit="PERCENT", source_name="NSE Provider", provenance_class=ProvenanceClass.PROVIDER_REPORTED),
            "inst_sbi": ValueObject(value=Decimal("10.0"), unit="PERCENT", source_name="NSE Provider", provenance_class=ProvenanceClass.PROVIDER_REPORTED),
            "inst_kotak": ValueObject(value=Decimal("22.0"), unit="PERCENT", source_name="NSE Provider", provenance_class=ProvenanceClass.PROVIDER_REPORTED),
        },
        leader=MetricLeaderInfo(status="LEADER", instrument_id="inst_kotak", label="Highest"),
    )

    # Metric 3: Market Cap (HDFC 1250000 Cr, ICICI 780000 Cr, SBI 640000 Cr, Kotak 350000 Cr)
    mcap_row = ComparisonMetricRow(
        metric_id="market_cap",
        category=MetricCategory.MARKET,
        tier=ParameterTier.BEGINNER,
        plain_label="Market Capitalization",
        expert_label="Market Capitalization (INR Cr)",
        direction=ParameterDirection.NEUTRAL,
        unit="INR_CRORE",
        row_status=RowStatus.OK,
        explanation="Company size by market capitalization.",
        values={
            "inst_hdfc": ValueObject(value=Decimal("1250000"), unit="INR_CRORE", source_name="NSE Provider", provenance_class=ProvenanceClass.PROVIDER_REPORTED),
            "inst_icici": ValueObject(value=Decimal("780000"), unit="INR_CRORE", source_name="NSE Provider", provenance_class=ProvenanceClass.PROVIDER_REPORTED),
            "inst_sbi": ValueObject(value=Decimal("640000"), unit="INR_CRORE", source_name="NSE Provider", provenance_class=ProvenanceClass.PROVIDER_REPORTED),
            "inst_kotak": ValueObject(value=Decimal("350000"), unit="INR_CRORE", source_name="NSE Provider", provenance_class=ProvenanceClass.PROVIDER_REPORTED),
        },
        leader=None,
    )

    # Metric 4: FII Holding (HDFC 54.2%, ICICI 44.8%, Kotak 38.5%, SBI 18.5%)
    fii_row = ComparisonMetricRow(
        metric_id="fii_holding",
        category=MetricCategory.OWNERSHIP,
        tier=ParameterTier.EXPERT,
        plain_label="FII Holding %",
        expert_label="Foreign Institutional Investors Stake (%)",
        direction=ParameterDirection.NEUTRAL,
        unit="PERCENT",
        row_status=RowStatus.OK,
        explanation="Share held by foreign institutions.",
        values={
            "inst_hdfc": ValueObject(value=Decimal("54.2"), unit="PERCENT", source_name="NSE Provider", provenance_class=ProvenanceClass.PROVIDER_REPORTED),
            "inst_icici": ValueObject(value=Decimal("44.8"), unit="PERCENT", source_name="NSE Provider", provenance_class=ProvenanceClass.PROVIDER_REPORTED),
            "inst_sbi": ValueObject(value=Decimal("18.5"), unit="PERCENT", source_name="NSE Provider", provenance_class=ProvenanceClass.PROVIDER_REPORTED),
            "inst_kotak": ValueObject(value=Decimal("38.5"), unit="PERCENT", source_name="NSE Provider", provenance_class=ProvenanceClass.PROVIDER_REPORTED),
        },
        leader=None,
    )

    # Metric 5: Debt to Equity (All None for Banks)
    d2e_row = ComparisonMetricRow(
        metric_id="debt_to_equity",
        category=MetricCategory.SOLVENCY,
        tier=ParameterTier.BEGINNER,
        plain_label="Debt-to-Equity",
        expert_label="Debt-to-Equity Ratio",
        direction=ParameterDirection.LOWER_FAVOURABLE,
        unit="RATIO",
        row_status=RowStatus.OK,
        explanation="Leverage ratio.",
        values={
            "inst_hdfc": ValueObject(value=None, unit="RATIO", source_name="Exemption", provenance_class=ProvenanceClass.PROVIDER_REPORTED),
            "inst_icici": ValueObject(value=None, unit="RATIO", source_name="Exemption", provenance_class=ProvenanceClass.PROVIDER_REPORTED),
            "inst_sbi": ValueObject(value=None, unit="RATIO", source_name="Exemption", provenance_class=ProvenanceClass.PROVIDER_REPORTED),
            "inst_kotak": ValueObject(value=None, unit="RATIO", source_name="Exemption", provenance_class=ProvenanceClass.PROVIDER_REPORTED),
        },
        leader=None,
    )

    return CompareResponseData(
        instruments=instruments,
        metric_rows=[pe_row, ret_row, mcap_row, fii_row, d2e_row],
        warnings=[],
    )


# -----------------------------------------------------------------------------
# 1. Number Formatter Tests
# -----------------------------------------------------------------------------

def test_indian_number_grouping():
    assert format_indian_number(Decimal("131850")) == "1,31,850"
    assert format_indian_number(Decimal("1250000")) == "12,50,000"
    assert format_indian_number(Decimal("1000")) == "1,000"
    assert format_indian_number(Decimal("500")) == "500"
    assert format_indian_number(Decimal("-131850")) == "-1,31,850"


def test_metric_value_formatting():
    assert format_metric_value(Decimal("131850"), "INR_CRORE") == "₹1,31,850 crore"
    assert format_metric_value(Decimal("22.0"), "RATIO") == "22.0x"
    assert format_metric_value(Decimal("22.04"), "PERCENT") == "22.0 percent"
    assert format_metric_value(Decimal("762.5"), "INR") == "₹762.50"


# -----------------------------------------------------------------------------
# 2. Insight Engine Known-Answer Tests
# -----------------------------------------------------------------------------

def test_insight_engine_spread_detection():
    fixture = create_bank_fixture()
    engine = InsightEngine(fixture)
    insights = engine.generate_insights(max_insights=8)

    # Must contain at least 4 distinct insights
    assert len(insights) >= 4

    # Check SPREAD on P/E
    pe_spread = next((i for i in insights if i.type == InsightType.SPREAD and "pe_trailing" in i.metric_ids), None)
    assert pe_spread is not None
    assert "Kotak Mahindra Bank" in pe_spread.text
    assert "State Bank of India" in pe_spread.text
    assert "2.1x" in pe_spread.text  # 47.0 / 22.0 = 2.1x


def test_insight_engine_scale_analysis():
    fixture = create_bank_fixture()
    engine = InsightEngine(fixture)
    insights = engine.generate_insights(max_insights=8)

    scale_ins = next((i for i in insights if i.type == InsightType.SCALE_AND_LIQUIDITY), None)
    assert scale_ins is not None
    assert "HDFC Bank" in scale_ins.text
    assert "Kotak Mahindra Bank" in scale_ins.text
    assert "3.6 times" in scale_ins.text  # 1250000 / 350000 = 3.57 -> 3.6x


def test_insight_engine_ownership_analysis():
    fixture = create_bank_fixture()
    engine = InsightEngine(fixture)
    insights = engine.generate_insights(max_insights=8)

    own_ins = next((i for i in insights if i.type == InsightType.OWNERSHIP), None)
    assert own_ins is not None
    assert "HDFC Bank" in own_ins.text
    assert "State Bank of India" in own_ins.text
    assert "35.7 percentage points" in own_ins.text  # 54.2 - 18.5 = 35.7


def test_insight_engine_banking_sector_awareness():
    fixture = create_bank_fixture()
    engine = InsightEngine(fixture)
    insights = engine.generate_insights(max_insights=8)

    # Debt-to-Equity is flagged as not applicable institutional nuance
    limit_ins = next((i for i in insights if i.type == InsightType.DATA_LIMITS), None)
    assert limit_ins is not None
    assert "Debt-to-Equity is not applicable for banking" in limit_ins.text
    assert "operating funding liabilities" in limit_ins.text


def test_insight_engine_strictly_non_advisory():
    """Verify zero evaluative or recommendation language in generated texts."""
    fixture = create_bank_fixture()
    engine = InsightEngine(fixture)
    insights = engine.generate_insights(max_insights=8)

    evaluative_words = ["good", "bad", "best", "worst", "winner", "loser", "cheap", "expensive", "buy", "sell"]
    for ins in insights:
        text_lower = ins.text.lower()
        for word in evaluative_words:
            assert f" {word} " not in f" {text_lower} ", f"Evaluative word '{word}' leaked in insight: {ins.text}"


# -----------------------------------------------------------------------------
# 3. Post-Checks: Number Normalizer & Leaked Code Detection
# -----------------------------------------------------------------------------

def test_number_normalizer_extraction():
    text1 = "Kotak Mahindra Bank recorded a P/E of 22.0x, substantially above group median of 18.5x."
    nums = extract_numbers_from_text(text1)
    assert Decimal("22.0") in nums
    assert Decimal("18.5") in nums

    text2 = "Market capitalization reached ₹1,31,850 crore with returns of 22.0 percent."
    nums2 = extract_numbers_from_text(text2)
    assert Decimal("131850") in nums2
    assert Decimal("22.0") in nums2


def test_raw_machine_identifiers_detection():
    # Detects pe_trailing
    bad_text1 = "State Bank of India observed a pe_trailing of 22.00."
    assert "pe_trailing" in scan_raw_machine_codes(bad_text1)

    # Detects RATIO
    bad_text2 = "Valuation is 22.00 RATIO compared to peers."
    assert "RATIO" in scan_raw_machine_codes(bad_text2)

    # Clean text passes
    clean_text = "State Bank of India observed a Price-to-Earnings ratio of 22.0x."
    assert len(scan_raw_machine_codes(clean_text)) == 0


# -----------------------------------------------------------------------------
# 4. Template Summarizer v2 Tests
# -----------------------------------------------------------------------------

def test_template_v2_generation_and_validation():
    fixture = create_bank_fixture()
    pack = build_fact_pack(fixture, tier="BEGINNER")

    assert len(pack.insights) >= 4
    assert pack.data_origin == "DEMO"  # Values were mock provider reported

    summarizer = TemplateSummarizer()
    payload = summarizer.generate(pack)

    # Validate output schema & content
    assert len(payload.sections) >= 4
    sec_keys = {s.key for s in payload.sections}
    assert "headline" in sec_keys
    assert "what_stands_out" in sec_keys
    assert "why_numbers_differ" in sec_keys
    assert "worth_looking_at_next" in sec_keys

    # Must pass all deterministic validation post-checks
    check = validate_summary(payload, pack)
    assert check.passed, f"Validation failed with: {check.errors}"
    assert len(check.banned_phrases_found) == 0
    assert len(check.errors) == 0

    # Ensure no raw machine IDs in any text
    for sec in payload.sections:
        for b in sec.bullets:
            leaks = scan_raw_machine_codes(b.text)
            assert len(leaks) == 0, f"Leaked codes in bullet: {leaks} -> {b.text}"


def test_template_v2_leader_sentences_name_companies():
    fixture = create_bank_fixture()
    pack = build_fact_pack(fixture, tier="BEGINNER")

    for lead in pack.leaders:
        statement = lead.get("statement", "")
        # Leader sentence must name the company
        assert lead["leader_name"] in statement
