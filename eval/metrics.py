"""Evaluation Metrics Module for Module 1 (Ground-Truth & Quality Harness).

Provides honest, reproducible metric calculations:
- Entity Precision, Recall, F1 (macro and overall)
- Relation Precision, Recall, F1 (overall and per relation type)
- Numeric accuracy (canonicalized unit normalization + tolerance check)
- Period accuracy
- Correct source page rate (exact or +/- 1 page in same section)
- False-accept rate among ACCEPTED facts
- Error categorization (parsing, entity resolution, relation misclassification, unit normalization, period/basis mismatch, hallucinated evidence)
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any


def normalize_entity_name(name: str | None) -> str:
    """Normalize corporate and individual entity names for robust matching."""
    if not name:
        return ""
    cleaned = name.strip().lower()
    # Normalize common abbreviations and suffixes
    cleaned = re.sub(r"\b(limited|ltd|pvt|private|inc|incorporated|corp|corporation)\b", "", cleaned)
    cleaned = re.sub(r"[^\w\s]", "", cleaned)
    return " ".join(cleaned.split())


def normalize_numeric_value(val: float | str | None, unit: str | None) -> float | None:
    """Canonicalize numeric values to INR Crore (or base unit)."""
    if val is None:
        return None
    if isinstance(val, (int, float)):
        num = float(val)
    else:
        # Strip currency symbols, commas, whitespace
        cleaned = re.sub(r"[₹$,\s]", "", str(val))
        try:
            num = float(cleaned)
        except ValueError:
            return None

    if not unit:
        return num

    u_lower = unit.strip().lower()
    if "lakh" in u_lower:
        # 100 Lakh = 1 Crore
        return num / 100.0
    if u_lower in ("inr", "rs", "rupees"):
        # 10,000,000 INR = 1 Crore
        return num / 10_000_000.0
    if "thousand" in u_lower:
        return num / 100_000.0
    if "crore" in u_lower:
        return num
    if "million" in u_lower and "usd" not in u_lower:
        # 10 Million = 1 Crore
        return num / 10.0

    return num


def is_numeric_match(
    gold_val: float | str | None,
    pred_val: float | str | None,
    gold_unit: str | None = None,
    pred_unit: str | None = None,
    rel_tol: float = 0.01,
    abs_tol: float = 0.05,
) -> bool:
    """Check if numeric value matches within tolerance after unit canonicalization."""
    g_num = normalize_numeric_value(gold_val, gold_unit)
    p_num = normalize_numeric_value(pred_val, pred_unit)

    if g_num is None or p_num is None:
        return False

    abs_diff = abs(g_num - p_num)
    if abs_diff <= abs_tol:
        return True

    denominator = max(abs(g_num), 1e-6)
    return (abs_diff / denominator) <= rel_tol


def is_page_match(
    gold_page: int | None,
    pred_page: int | None,
    gold_section: str | None = None,
    pred_section: str | None = None,
) -> bool:
    """Evaluate source page provenance with +/-1 tolerance within the same section."""
    if gold_page is None or pred_page is None:
        return False
    if gold_page == pred_page:
        return True
    # +/- 1 page tolerance if in the same document section
    if abs(gold_page - pred_page) <= 1:
        if gold_section and pred_section:
            return gold_section.strip().lower() == pred_section.strip().lower()
        return True
    return False


@dataclass
class EvalConfusionBreakdown:
    parsing_error: int = 0
    entity_resolution_error: int = 0
    relation_misclassification: int = 0
    normalization_unit_error: int = 0
    period_basis_mismatch: int = 0
    hallucinated_evidence: int = 0

    def to_dict(self) -> dict[str, int]:
        return {
            "PARSING_ERROR": self.parsing_error,
            "ENTITY_RESOLUTION_ERROR": self.entity_resolution_error,
            "RELATION_MISCLASSIFICATION": self.relation_misclassification,
            "NORMALIZATION_UNIT_ERROR": self.normalization_unit_error,
            "PERIOD_BASIS_MISMATCH": self.period_basis_mismatch,
            "HALLUCINATED_EVIDENCE": self.hallucinated_evidence,
        }


@dataclass
class RelationTypeMetrics:
    relation: str
    tp: int = 0
    fp: int = 0
    fn: int = 0

    @property
    def precision(self) -> float:
        return self.tp / (self.tp + self.fp) if (self.tp + self.fp) > 0 else 0.0

    @property
    def recall(self) -> float:
        return self.tp / (self.tp + self.fn) if (self.tp + self.fn) > 0 else 0.0

    @property
    def f1(self) -> float:
        p, r = self.precision, self.recall
        return (2 * p * r) / (p + r) if (p + r) > 0 else 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "relation": self.relation,
            "tp": self.tp,
            "fp": self.fp,
            "fn": self.fn,
            "precision": round(self.precision, 4),
            "recall": round(self.recall, 4),
            "f1": round(self.f1, 4),
        }


@dataclass
class EvaluationReport:
    total_gold: int
    total_predictions: int
    true_positives: int
    false_positives: int
    false_negatives: int
    precision: float
    recall: float
    f1: float
    entity_precision: float
    entity_recall: float
    entity_f1: float
    numeric_accuracy: float
    period_accuracy: float
    correct_source_page_rate: float
    false_accept_rate: float
    per_relation: dict[str, dict[str, Any]] = field(default_factory=dict)
    confusion_by_category: dict[str, int] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "total_gold": self.total_gold,
            "total_predictions": self.total_predictions,
            "true_positives": self.true_positives,
            "false_positives": self.false_positives,
            "false_negatives": self.false_negatives,
            "precision": round(self.precision, 4),
            "recall": round(self.recall, 4),
            "f1": round(self.f1, 4),
            "entity_precision": round(self.entity_precision, 4),
            "entity_recall": round(self.entity_recall, 4),
            "entity_f1": round(self.entity_f1, 4),
            "numeric_accuracy": round(self.numeric_accuracy, 4),
            "period_accuracy": round(self.period_accuracy, 4),
            "correct_source_page_rate": round(self.correct_source_page_rate, 4),
            "false_accept_rate": round(self.false_accept_rate, 4),
            "per_relation": self.per_relation,
            "confusion_by_category": self.confusion_by_category,
        }


def match_item(gold: dict[str, Any], pred: dict[str, Any]) -> tuple[bool, str | None]:
    """Determine whether pred matches gold, and if not, classify the error category.

    Returns:
        (is_match, error_category_if_fp)
    """
    # 1. Subject Entity check
    gold_subj = normalize_entity_name(gold.get("subject"))
    pred_subj = normalize_entity_name(pred.get("subject"))
    if gold_subj != pred_subj:
        return False, "ENTITY_RESOLUTION_ERROR"

    # 2. Relation check
    gold_rel = (gold.get("relation") or "").strip().upper()
    pred_rel = (pred.get("relation") or "").strip().upper()
    if gold_rel != pred_rel:
        return False, "RELATION_MISCLASSIFICATION"

    # 3. Object / Value check
    is_fact = gold.get("type") == "fact"
    if is_fact:
        # Numeric fact comparison
        g_val = gold.get("object_or_value")
        p_val = pred.get("object_or_value")
        g_unit = gold.get("unit")
        p_unit = pred.get("unit")

        # Check raw without unit first to see if it's a normalization unit error
        g_raw = normalize_numeric_value(g_val, None)
        p_raw = normalize_numeric_value(p_val, None)
        num_ok = is_numeric_match(g_val, p_val, g_unit, p_unit)
        if not num_ok:
            # If raw numbers match but unit canonicalization failed -> unit error
            if g_raw is not None and p_raw is not None and abs(g_raw - p_raw) <= 0.05:
                return False, "NORMALIZATION_UNIT_ERROR"
            return False, "PARSING_ERROR"
    else:
        # Categorical / Corporate relation
        gold_obj = normalize_entity_name(str(gold.get("object_or_value", "")))
        pred_obj = normalize_entity_name(str(pred.get("object_or_value", "")))
        if gold_obj != pred_obj:
            return False, "ENTITY_RESOLUTION_ERROR"

    # 4. Period & Basis check
    g_period = (gold.get("period") or "").strip().upper()
    p_period = (pred.get("period") or "").strip().upper()
    g_basis = (gold.get("basis") or "").strip().lower()
    p_basis = (pred.get("basis") or "").strip().lower()

    if g_period != p_period:
        return False, "PERIOD_BASIS_MISMATCH"
    if g_basis and p_basis and g_basis != p_basis:
        return False, "PERIOD_BASIS_MISMATCH"

    # 5. Evidence check
    pred_quote = pred.get("quote") or ""
    if not pred_quote.strip() or len(pred_quote.strip()) < 5:
        return False, "HALLUCINATED_EVIDENCE"

    return True, None


def evaluate_predictions(
    gold_items: list[dict[str, Any]],
    predictions: list[dict[str, Any]],
) -> EvaluationReport:
    """Run full evaluation between ground-truth items and candidate predictions."""
    confusion = EvalConfusionBreakdown()

    # Track matched gold and prediction indices
    matched_gold_indices = set()
    matched_pred_indices = set()

    # Per-relation tracking
    all_relations = set(
        [(g.get("relation") or "").strip().upper() for g in gold_items if g.get("relation")]
        + [(p.get("relation") or "").strip().upper() for p in predictions if p.get("relation")]
    )
    rel_trackers: dict[str, RelationTypeMetrics] = {
        r: RelationTypeMetrics(relation=r) for r in all_relations if r
    }

    numeric_tested = 0
    numeric_correct = 0
    period_tested = 0
    period_correct = 0
    page_tested = 0
    page_correct = 0

    accepted_preds_total = 0
    accepted_preds_false = 0

    # 1. Match predictions against gold items
    for p_idx, pred in enumerate(predictions):
        p_rel = (pred.get("relation") or "").strip().upper()
        p_status = (pred.get("status") or "").strip().upper()
        if p_status in ("ACCEPTED", "RESOLVED"):
            accepted_preds_total += 1

        best_gold_idx = None

        for g_idx, gold in enumerate(gold_items):
            if g_idx in matched_gold_indices:
                continue

            matches, _ = match_item(gold, pred)
            if matches:
                best_gold_idx = g_idx
                break

        if best_gold_idx is not None:
            matched_gold_indices.add(best_gold_idx)
            matched_pred_indices.add(p_idx)
            gold_match = gold_items[best_gold_idx]

            if p_rel in rel_trackers:
                rel_trackers[p_rel].tp += 1

            # Numeric accuracy check
            if gold_match.get("type") == "fact":
                numeric_tested += 1
                if is_numeric_match(
                    gold_match.get("object_or_value"),
                    pred.get("object_or_value"),
                    gold_match.get("unit"),
                    pred.get("unit"),
                ):
                    numeric_correct += 1

            # Period accuracy
            period_tested += 1
            if (gold_match.get("period") or "").strip().upper() == (
                pred.get("period") or ""
            ).strip().upper():
                period_correct += 1

            # Source page accuracy (+/- 1 page within section)
            page_tested += 1
            if is_page_match(
                gold_match.get("page"),
                pred.get("page"),
                gold_match.get("section_path"),
                pred.get("section_path"),
            ):
                page_correct += 1
        else:
            # False Positive
            if p_rel in rel_trackers:
                rel_trackers[p_rel].fp += 1
            if p_status in ("ACCEPTED", "RESOLVED"):
                accepted_preds_false += 1

            # Determine precise error category
            pred_quote = (pred.get("quote") or "").strip()
            pred_subj_norm = normalize_entity_name(pred.get("subject"))

            if not pred_quote or len(pred_quote) < 5:
                confusion.hallucinated_evidence += 1
            else:
                # Find gold items with matching subject
                same_subj_golds = [
                    g for g in gold_items if normalize_entity_name(g.get("subject")) == pred_subj_norm
                ]
                if not same_subj_golds:
                    confusion.entity_resolution_error += 1
                else:
                    same_rel_golds = [
                        g for g in same_subj_golds if (g.get("relation") or "").strip().upper() == p_rel
                    ]
                    if same_rel_golds:
                        # Subject and relation match, so error is period, unit, or parsing
                        g_sample = same_rel_golds[0]
                        g_period = (g_sample.get("period") or "").strip().upper()
                        p_period = (pred.get("period") or "").strip().upper()
                        if g_period != p_period:
                            confusion.period_basis_mismatch += 1
                        else:
                            # Check unit vs raw value
                            g_val = g_sample.get("object_or_value")
                            p_val = pred.get("object_or_value")
                            g_raw = normalize_numeric_value(g_val, None)
                            p_raw = normalize_numeric_value(p_val, None)
                            if g_raw is not None and p_raw is not None and abs(g_raw - p_raw) <= 0.05:
                                confusion.normalization_unit_error += 1
                            else:
                                confusion.parsing_error += 1
                    else:
                        confusion.relation_misclassification += 1

    # 2. Count False Negatives (unmatched gold items)
    for g_idx, gold in enumerate(gold_items):
        if g_idx not in matched_gold_indices:
            g_rel = (gold.get("relation") or "").strip().upper()
            if g_rel in rel_trackers:
                rel_trackers[g_rel].fn += 1

    tp = len(matched_pred_indices)
    fp = len(predictions) - tp
    fn = len(gold_items) - len(matched_gold_indices)

    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = (2 * precision * recall) / (precision + recall) if (precision + recall) > 0 else 0.0

    # Entity level evaluation
    gold_entities = {
        normalize_entity_name(g.get("subject")) for g in gold_items if g.get("subject")
    }
    gold_entities.update(
        {
            normalize_entity_name(str(g.get("object_or_value")))
            for g in gold_items
            if g.get("type") == "relation" and g.get("object_or_value")
        }
    )
    pred_entities = {
        normalize_entity_name(p.get("subject")) for p in predictions if p.get("subject")
    }
    pred_entities.update(
        {
            normalize_entity_name(str(p.get("object_or_value")))
            for p in predictions
            if p.get("type") == "relation" and p.get("object_or_value")
        }
    )
    # Remove empty string
    gold_entities.discard("")
    pred_entities.discard("")

    entity_tp = len(gold_entities.intersection(pred_entities))
    entity_fp = len(pred_entities - gold_entities)
    entity_fn = len(gold_entities - pred_entities)
    e_p = entity_tp / (entity_tp + entity_fp) if (entity_tp + entity_fp) > 0 else 0.0
    e_r = entity_tp / (entity_tp + entity_fn) if (entity_tp + entity_fn) > 0 else 0.0
    e_f1 = (2 * e_p * e_r) / (e_p + e_r) if (e_p + e_r) > 0 else 0.0

    numeric_acc = numeric_correct / numeric_tested if numeric_tested > 0 else 1.0
    period_acc = period_correct / period_tested if period_tested > 0 else 1.0
    page_rate = page_correct / page_tested if page_tested > 0 else 1.0
    far = (
        accepted_preds_false / accepted_preds_total
        if accepted_preds_total > 0
        else 0.0
    )

    return EvaluationReport(
        total_gold=len(gold_items),
        total_predictions=len(predictions),
        true_positives=tp,
        false_positives=fp,
        false_negatives=fn,
        precision=precision,
        recall=recall,
        f1=f1,
        entity_precision=e_p,
        entity_recall=e_r,
        entity_f1=e_f1,
        numeric_accuracy=numeric_acc,
        period_accuracy=period_acc,
        correct_source_page_rate=page_rate,
        false_accept_rate=far,
        per_relation={k: v.to_dict() for k, v in rel_trackers.items()},
        confusion_by_category=confusion.to_dict(),
    )
