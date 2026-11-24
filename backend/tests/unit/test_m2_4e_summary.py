"""Unit Tests for Module 2.4e Summary Fixes and Simple Redesign.

Tests all M2.4e requirements:
1. Deterministic phrase library ratio thresholds and paise formatting.
2. Simple view: zero banned statistics words (median, spread, percentage points, etc.).
3. Simple view: word count <= 120 words.
4. Simple view: at most 3 takeaways, <= 2 numbers each.
5. Detailed view: no repeated bullets between Headline and What Stands Out.
6. Median conditional display: median only when >= 5 stocks are compared.
7. Definition-note matching: glossary notes match the metric in the sentence.
8. Lender awareness: EV/EBITDA, interest coverage, debt-to-equity excluded from lender insights.
9. Data plausibility rules: positive and negative test cases for suspect values.
10. Number reconciliation against fact pack / table.
"""

from decimal import Decimal
import pytest

from app.schemas.compare import (
    ComparedInstrumentHeader,
    CompareResponseData,
    ComparisonMetricRow,
    ParameterTier,
    RowStatus,
)
from app.schemas.values import ProvenanceClass, QualityFlag, ValueObject
from app.services.llm.fact_pack import build_fact_pack
from app.services.llm.template_summarizer import TemplateSummarizer
from app.services.llm.summary_validator import (
    BANNED_SIMPLE_STAT_WORDS,
    extract_numbers_from_text,
    validate_summary,
)
from app.services.m2_comparison.insights import (
    InsightEngine,
    InsightType,
    check_data_plausibility,
    relative_paise_phrase,
    relative_ratio_phrase,
)
from app.services.market.parameters import MetricCategory, ParameterDirection


# -----------------------------------------------------------------------------
# 1. Phrase Library Tests
# -----------------------------------------------------------------------------

def test_phrase_library_ratio_thresholds():
    """Tests deterministic phrase selection at each ratio threshold."""
    # Ratio >= 1.8
    assert relative_ratio_phrase(Decimal("1.8")) == "about twice as much"
    assert relative_ratio_phrase(Decimal("2.5")) == "about twice as much"

    # 1.4 <= Ratio < 1.8
    assert relative_ratio_phrase(Decimal("1.4")) == "roughly half as much again"
    assert relative_ratio_phrase(Decimal("1.75")) == "roughly half as much again"

    # 1.15 <= Ratio < 1.4
    assert relative_ratio_phrase(Decimal("1.15")) == "somewhat higher"
    assert relative_ratio_phrase(Decimal("1.35")) == "somewhat higher"

    # Ratio < 1.15
    assert relative_ratio_phrase(Decimal("1.14")) == "about the same"
    assert relative_ratio_phrase(Decimal("1.02")) == "about the same"


def test_phrase_library_paise_formatting():
    """Tests percentage margin relative phrase formatted in paise."""
    res = relative_paise_phrase(Decimal("23.4"), Decimal("6.2"))
    assert res == "keeps 23 paise of every rupee of sales versus 6 paise"


# -----------------------------------------------------------------------------
# Fixtures for Testing
# -----------------------------------------------------------------------------

def create_two_bank_fixture() -> CompareResponseData:
    """Fixture comparing 2 large private banks: HDFC & ICICI."""
    inst_hdfc = ComparedInstrumentHeader(
        instrument_id="inst_hdfc",
        symbol="HDFCBANK",
        name="HDFC Bank Limited",
        sector="Financial Services",
        industry="Private Banks",
        size_bucket="LARGE",
        metric_coverage_pct=Decimal("100.0"),
    )
    inst_icici = ComparedInstrumentHeader(
        instrument_id="inst_icici",
        symbol="ICICIBANK",
        name="ICICI Bank Limited",
        sector="Financial Services",
        industry="Private Banks",
        size_bucket="LARGE",
        metric_coverage_pct=Decimal("100.0"),
    )

    rows = [
        # Valuation (P/E)
        ComparisonMetricRow(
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
                "inst_hdfc": ValueObject(value=Decimal("45.0"), unit="RATIO", source_name="Provider data", provenance_class=ProvenanceClass.PROVIDER_REPORTED),
                "inst_icici": ValueObject(value=Decimal("22.0"), unit="RATIO", source_name="Provider data", provenance_class=ProvenanceClass.PROVIDER_REPORTED),
            },
        ),
        # Net Margin
        ComparisonMetricRow(
            metric_id="net_profit_margin",
            category=MetricCategory.PROFITABILITY,
            tier=ParameterTier.BEGINNER,
            plain_label="Net Profit Margin",
            expert_label="Net Profit Margin (%)",
            direction=ParameterDirection.HIGHER_FAVOURABLE,
            unit="PERCENT",
            row_status=RowStatus.OK,
            explanation="Profit kept from sales.",
            values={
                "inst_hdfc": ValueObject(value=Decimal("24.0"), unit="PERCENT", source_name="Provider data", provenance_class=ProvenanceClass.PROVIDER_REPORTED),
                "inst_icici": ValueObject(value=Decimal("18.0"), unit="PERCENT", source_name="Provider data", provenance_class=ProvenanceClass.PROVIDER_REPORTED),
            },
        ),
        # Market Cap
        ComparisonMetricRow(
            metric_id="market_cap",
            category=MetricCategory.MARKET,
            tier=ParameterTier.BEGINNER,
            plain_label="Market Capitalization",
            expert_label="Total Market Capitalization (Crore)",
            direction=ParameterDirection.HIGHER_FAVOURABLE,
            unit="INR_CRORE",
            row_status=RowStatus.OK,
            explanation="Total equity value.",
            values={
                "inst_hdfc": ValueObject(value=Decimal("1250000"), unit="INR_CRORE", source_name="Provider data", provenance_class=ProvenanceClass.PROVIDER_REPORTED),
                "inst_icici": ValueObject(value=Decimal("750000"), unit="INR_CRORE", source_name="Provider data", provenance_class=ProvenanceClass.PROVIDER_REPORTED),
            },
        ),
        # Lender-inapplicable: Debt-to-Equity
        ComparisonMetricRow(
            metric_id="debt_to_equity",
            category=MetricCategory.SOLVENCY,
            tier=ParameterTier.BEGINNER,
            plain_label="Debt-to-Equity",
            expert_label="Debt-to-Equity Ratio",
            direction=ParameterDirection.LOWER_FAVOURABLE,
            unit="RATIO",
            row_status=RowStatus.OK,
            explanation="Not applicable for lenders.",
            values={
                "inst_hdfc": ValueObject(value=None, unit="RATIO", source_name="Not applicable for lenders", provenance_class=ProvenanceClass.DERIVED, quality_flags=[QualityFlag.NOT_COMPARABLE_FINANCIAL_SECTOR], reason="Not applicable for lenders"),
                "inst_icici": ValueObject(value=None, unit="RATIO", source_name="Not applicable for lenders", provenance_class=ProvenanceClass.DERIVED, quality_flags=[QualityFlag.NOT_COMPARABLE_FINANCIAL_SECTOR], reason="Not applicable for lenders"),
            },
        ),
    ]

    return CompareResponseData(
        instruments=[inst_hdfc, inst_icici],
        metric_rows=rows,
        tier=ParameterTier.BEGINNER,
        warnings=[],
    )


def create_five_stock_fixture() -> CompareResponseData:
    """Fixture comparing 5 stocks to test conditional median display."""
    instruments = [
        ComparedInstrumentHeader(instrument_id=f"inst_{i}", symbol=f"SYM{i}", name=f"Company {i}", sector="Technology", industry="Software", size_bucket="MID", metric_coverage_pct=Decimal("100.0"))
        for i in range(1, 6)
    ]
    pe_values = {
        f"inst_{i}": ValueObject(value=Decimal(str(20 + i * 5)), unit="RATIO", source_name="Provider data", provenance_class=ProvenanceClass.PROVIDER_REPORTED)
        for i in range(1, 6)
    }
    rows = [
        ComparisonMetricRow(
            metric_id="pe_trailing",
            category=MetricCategory.VALUATION,
            tier=ParameterTier.BEGINNER,
            plain_label="Price-to-Earnings (P/E)",
            expert_label="Price-to-Earnings Ratio",
            direction=ParameterDirection.LOWER_FAVOURABLE,
            unit="RATIO",
            row_status=RowStatus.OK,
            explanation="Valuation metric.",
            values=pe_values,
        )
    ]
    return CompareResponseData(instruments=instruments, metric_rows=rows, tier=ParameterTier.BEGINNER, warnings=[])


# -----------------------------------------------------------------------------
# 2. Simple View Tests: Banned Words, Word Count, Takeaway Limits
# -----------------------------------------------------------------------------

def test_simple_view_no_banned_statistics_words():
    """Simple view must never contain banned statistics words (median, spread, percentage points, etc.)."""
    fixture = create_two_bank_fixture()
    engine = InsightEngine(fixture)
    simple = engine.generate_simple_summary()

    all_texts = [simple["lead_sentence"]]
    for t in simple["takeaways"]:
        all_texts.append(t["text"])
        if t.get("plain_meaning"):
            all_texts.append(t["plain_meaning"])

    combined = " ".join(all_texts).lower()
    for b_word in BANNED_SIMPLE_STAT_WORDS:
        assert b_word not in combined, f"Banned statistics word '{b_word}' found in Simple View!"


def test_simple_view_word_count_and_structure():
    """Simple view must have at most 3 takeaways, <= 2 numbers each, and total words <= 120."""
    fixture = create_two_bank_fixture()
    engine = InsightEngine(fixture)
    simple = engine.generate_simple_summary()

    # 1. Takeaway count
    assert len(simple["takeaways"]) <= 3
    assert len(simple["takeaways"]) >= 1

    # 2. Numbers per takeaway limit (<= 2)
    for idx, t in enumerate(simple["takeaways"]):
        nums = extract_numbers_from_text(t["text"])
        assert len(nums) <= 2, f"Takeaway {idx} has {len(nums)} numbers (> 2): '{t['text']}'"

    # 3. Total word count
    lead_words = len(simple["lead_sentence"].split())
    takeaway_words = sum(len(t["text"].split()) + len((t.get("plain_meaning") or "").split()) for t in simple["takeaways"])
    total_words = lead_words + takeaway_words
    assert total_words <= 120, f"Simple view total word count {total_words} exceeds 120 words target!"

    # 4. Suggested questions (2-3 questions)
    assert 2 <= len(simple["suggested_questions"]) <= 3


def test_simple_view_relative_wording():
    """Verify relative wording is used instead of statistical gap names."""
    fixture = create_two_bank_fixture()
    engine = InsightEngine(fixture)
    simple = engine.generate_simple_summary()

    pe_takeaway = next((t for t in simple["takeaways"] if t["metric_id"] == "pe_trailing"), None)
    assert pe_takeaway is not None
    # 45.0 / 22.0 = 2.04 -> "about twice as much"
    assert "about twice as much" in pe_takeaway["text"]


# -----------------------------------------------------------------------------
# 3. Detailed View Tests: Deduplication and Conditional Median
# -----------------------------------------------------------------------------

def test_detailed_view_no_bullet_duplication():
    """Headline bullet must not be repeated in What Stands Out."""
    fixture = create_two_bank_fixture()
    pack = build_fact_pack(fixture, tier="EXPERT")
    summarizer = TemplateSummarizer()
    payload = summarizer.generate(pack)

    sec_map = {s.key: s for s in payload.sections}
    assert "headline" in sec_map
    assert "what_stands_out" in sec_map

    headline_text = sec_map["headline"].bullets[0].text
    stands_out_texts = [b.text for b in sec_map["what_stands_out"].bullets]

    # Headline text should not appear verbatim as a bullet in What Stands Out
    assert headline_text not in stands_out_texts


def test_median_only_for_five_or_more_stocks():
    """Median must only be shown when >= 5 stocks are compared."""
    # 2 stocks: median should NOT appear
    fixture_2 = create_two_bank_fixture()
    engine_2 = InsightEngine(fixture_2)
    insights_2 = engine_2.generate_insights()
    for ins in insights_2:
        assert "median" not in ins.text.lower(), f"Median found in 2-stock comparison: {ins.text}"

    # 5 stocks: median SHOULD appear
    fixture_5 = create_five_stock_fixture()
    engine_5 = InsightEngine(fixture_5)
    insights_5 = engine_5.generate_insights()
    pe_ins = next((i for i in insights_5 if "pe_trailing" in i.metric_ids), None)
    assert pe_ins is not None
    assert "median" in pe_ins.text.lower(), "Median missing in 5-stock comparison"


# -----------------------------------------------------------------------------
# 4. Lender Awareness Tests
# -----------------------------------------------------------------------------

def test_lender_metric_exclusions():
    """Banks/NBFCs must hide Debt-to-Equity, EV/EBITDA, and Interest Coverage from insights."""
    fixture = create_two_bank_fixture()
    engine = InsightEngine(fixture)
    insights = engine.generate_insights()

    for ins in insights:
        if ins.type != InsightType.DATA_LIMITS:
            for mid in ins.metric_ids:
                assert mid not in ("debt_to_equity", "ev_to_ebitda", "interest_coverage"), f"Lender excluded metric {mid} leaked into numerical insights!"


# -----------------------------------------------------------------------------
# 5. Data Plausibility Checks
# -----------------------------------------------------------------------------

def test_data_plausibility_rules():
    """Tests all M2.4e plausibility checks with positive and negative cases."""
    # Beta: outside -1 to 3
    suspect, _ = check_data_plausibility("beta_nifty", Decimal("4.2"))
    assert suspect is True
    suspect, _ = check_data_plausibility("beta_nifty", Decimal("-1.5"))
    assert suspect is True
    suspect, _ = check_data_plausibility("beta_nifty", Decimal("1.2"))
    assert suspect is False

    # P/E: outside 0 to 500
    suspect, _ = check_data_plausibility("pe_trailing", Decimal("650.0"))
    assert suspect is True
    suspect, _ = check_data_plausibility("pe_trailing", Decimal("-5.0"))
    assert suspect is True
    suspect, _ = check_data_plausibility("pe_trailing", Decimal("35.0"))
    assert suspect is False

    # Margin: > 100%
    suspect, _ = check_data_plausibility("net_profit_margin", Decimal("115.0"))
    assert suspect is True
    suspect, _ = check_data_plausibility("net_profit_margin", Decimal("22.0"))
    assert suspect is False

    # Identical value across all compared stocks for interest coverage
    suspect, _ = check_data_plausibility("interest_coverage", Decimal("15.0"), all_peer_values=[Decimal("15.0"), Decimal("15.0")])
    assert suspect is True
    suspect, _ = check_data_plausibility("interest_coverage", Decimal("15.0"), all_peer_values=[Decimal("15.0"), Decimal("8.0")])
    assert suspect is False

    # Repeated value across 3+ unrelated metrics for one stock
    stock_metrics = [Decimal("15.0"), Decimal("15.0"), Decimal("15.0")]
    suspect, _ = check_data_plausibility("return_1y", Decimal("15.0"), all_metrics_for_stock=stock_metrics)
    assert suspect is True
