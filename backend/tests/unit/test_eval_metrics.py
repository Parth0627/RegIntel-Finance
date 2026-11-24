"""Unit tests for eval/metrics.py using synthetic known-answer datasets (K2)."""

import sys
from pathlib import Path

# Ensure root is in path so eval.metrics can be imported
ROOT_DIR = Path(__file__).resolve().parent.parent.parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from eval.metrics import (  # noqa: E402
    evaluate_predictions,
    is_numeric_match,
    is_page_match,
    normalize_entity_name,
    normalize_numeric_value,
)


def test_normalize_entity_name():
    assert normalize_entity_name("Waaree Energies Limited") == "waaree energies"
    assert normalize_entity_name("Premier Energies Ltd.") == "premier energies"
    assert normalize_entity_name("State Bank of India") == "state bank of india"
    assert normalize_entity_name("Hitesh Chimanlal Doshi") == "hitesh chimanlal doshi"
    assert normalize_entity_name("") == ""
    assert normalize_entity_name(None) == ""


def test_normalize_numeric_value():
    # Plain floats and strings
    assert normalize_numeric_value(11398.33, "INR Crore") == 11398.33
    assert normalize_numeric_value("₹ 11,398.33", "INR Crore") == 11398.33

    # Lakhs to Crore (100 Lakhs = 1 Crore)
    assert normalize_numeric_value(675087, "INR Lakh") == 6750.87
    assert normalize_numeric_value("675,087", "Lakhs") == 6750.87

    # Raw INR to Crore (10,000,000 INR = 1 Crore)
    assert normalize_numeric_value(28542600000, "INR") == 2854.26
    assert normalize_numeric_value("28,542,600,000", "Rupees") == 2854.26

    # None and invalid cases
    assert normalize_numeric_value(None, "INR Crore") is None
    assert normalize_numeric_value("invalid_str", "INR Crore") is None


def test_is_numeric_match():
    # Exact match
    assert is_numeric_match(100.0, 100.0, "INR Crore", "INR Crore")

    # Within 1% tolerance
    assert is_numeric_match(100.0, 100.5, "INR Crore", "INR Crore")

    # Outside 1% tolerance
    assert not is_numeric_match(100.0, 102.5, "INR Crore", "INR Crore")

    # Unit conversion equivalence (Lakh to Crore)
    assert is_numeric_match(1274.38, 127438, "INR Crore", "INR Lakh")


def test_is_page_match():
    # Exact match
    assert is_page_match(84, 84)

    # +/- 1 page in same section
    assert is_page_match(84, 85, gold_section="Financials", pred_section="financials")
    assert is_page_match(85, 84, gold_section="Financials", pred_section="Financials")

    # +/- 1 page in different section
    assert not is_page_match(84, 85, gold_section="Financials", pred_section="Governance")

    # > 1 page difference
    assert not is_page_match(84, 87, gold_section="Financials", pred_section="Financials")


def test_evaluate_predictions_known_answers():
    """Verify metrics calculation against a synthetic dataset with known analytical answers."""
    gold_set = [
        {
            "gold_id": "g1",
            "type": "fact",
            "subject": "Waaree Energies Limited",
            "relation": "REVENUE_FROM_OPERATIONS",
            "object_or_value": 11398.33,
            "unit": "INR Crore",
            "period": "FY2024",
            "basis": "consolidated",
            "page": 84,
            "section_path": "Financials",
            "quote": "Waaree Energies Limited reported revenue of 11,398.33 crore in FY2024.",
        },
        {
            "gold_id": "g2",
            "type": "fact",
            "subject": "Waaree Energies Limited",
            "relation": "PAT_NET_PROFIT",
            "object_or_value": 1274.38,
            "unit": "INR Crore",
            "period": "FY2024",
            "basis": "consolidated",
            "page": 85,
            "section_path": "Financials",
            "quote": "Profit for the year was 1,274.38 crore in FY2024.",
        },
        {
            "gold_id": "g3",
            "type": "relation",
            "subject": "Hitesh Doshi",
            "relation": "PROMOTER_OF",
            "object_or_value": "Waaree Energies Limited",
            "period": "FY2024",
            "basis": "consolidated",
            "page": 105,
            "section_path": "Management",
            "quote": "Hitesh Doshi is the Promoter of Waaree Energies Limited.",
        },
        {
            "gold_id": "g4",
            "type": "relation",
            "subject": "State Bank of India",
            "relation": "LENDS_TO",
            "object_or_value": "Waaree Energies Limited",
            "period": "FY2024",
            "basis": "consolidated",
            "page": 160,
            "section_path": "Indebtedness",
            "quote": "State Bank of India lends to Waaree Energies Limited.",
        },
    ]

    # Predictions:
    # - pred1: exact match for g1 (Revenue) -> TP
    # - pred2: unit conversion match for g2 (PAT) with +/- 1 page in same section -> TP
    # - pred3: wrong entity for g3 -> FP (ENTITY_RESOLUTION_ERROR)
    # - pred4: hallucinated extra fact -> FP (status=ACCEPTED -> False Accept!)
    # g4 is not predicted -> FN
    predictions = [
        {
            "subject": "Waaree Energies Ltd",
            "relation": "REVENUE_FROM_OPERATIONS",
            "object_or_value": 11398.33,
            "unit": "INR Crore",
            "period": "FY2024",
            "basis": "consolidated",
            "page": 84,
            "section_path": "Financials",
            "quote": "Waaree Energies Limited reported revenue of 11,398.33 crore in FY2024.",
            "status": "ACCEPTED",
        },
        {
            "subject": "Waaree Energies Limited",
            "relation": "PAT_NET_PROFIT",
            "object_or_value": 127438.0,
            "unit": "INR Lakh",  # 127438 / 100 = 1274.38
            "period": "FY2024",
            "basis": "consolidated",
            "page": 86,  # page 86 vs 85 (+1 in same section)
            "section_path": "Financials",
            "quote": "Profit for the year was 1,274.38 crore in FY2024.",
            "status": "ACCEPTED",
        },
        {
            "subject": "Unknown Person",
            "relation": "PROMOTER_OF",
            "object_or_value": "Waaree Energies Limited",
            "period": "FY2024",
            "basis": "consolidated",
            "page": 105,
            "section_path": "Management",
            "quote": "Unknown Person is promoter.",
            "status": "OPEN",
        },
        {
            "subject": "Waaree Energies Limited",
            "relation": "REVENUE_FROM_OPERATIONS",
            "object_or_value": 99999.0,
            "unit": "INR Crore",
            "period": "FY2024",
            "basis": "consolidated",
            "page": 84,
            "section_path": "Financials",
            "quote": "Hallucinated revenue 99999 crore.",
            "status": "ACCEPTED",  # Erroneously accepted!
        },
    ]

    report = evaluate_predictions(gold_set, predictions)

    # Total gold: 4, Total pred: 4
    assert report.total_gold == 4
    assert report.total_predictions == 4

    # TP = 2 (pred1 matches g1, pred2 matches g2)
    # FP = 2 (pred3, pred4)
    # FN = 2 (g3, g4 unmatched)
    assert report.true_positives == 2
    assert report.false_positives == 2
    assert report.false_negatives == 2

    # Precision = 2 / (2 + 2) = 0.5
    # Recall = 2 / (2 + 2) = 0.5
    # F1 = 0.5
    assert report.precision == 0.5
    assert report.recall == 0.5
    assert report.f1 == 0.5

    # Numeric accuracy: 2 numeric facts tested (pred1, pred2), both match -> 1.0
    assert report.numeric_accuracy == 1.0

    # Period accuracy: 2 matched items, both have FY2024 -> 1.0
    assert report.period_accuracy == 1.0

    # Correct source page rate:
    # pred1: 84 vs 84 (exact)
    # pred2: 86 vs 85 (+1 page in same section)
    # Both pass -> 1.0
    assert report.correct_source_page_rate == 1.0

    # False-accept rate:
    # 3 predictions had status=ACCEPTED (pred1, pred2, pred4).
    # pred1, pred2 are TPs.
    # pred4 is FP.
    # FAR = 1 / 3 = 0.3333...
    assert abs(report.false_accept_rate - (1 / 3)) < 0.01

    # Confusion categories:
    # pred3 was ENTITY_RESOLUTION_ERROR
    # pred4 was PARSING_ERROR (value 99999 does not match 11398 or 1274)
    assert report.confusion_by_category["ENTITY_RESOLUTION_ERROR"] >= 1
