"""Evidence-Constrained Validation Engine - Pure Check Suite.

All checks are pure functions with granular, explainable diagnostic details:
1. ENTITY_EVIDENCE: Mentions present in cited passage
2. RELATION_SUPPORT: Positive cues present and negation absent
3. TYPE_CONSTRAINT: Allowed ontology matrix for subject, relation, and object
4. NUMERIC_CONSISTENCY: Number formatted in text, % in [0, 100], and ownership <= 100
5. TEMPORAL_CONSISTENCY: Period valid and not after filing date (unless projected)
6. CONFLICT_DETECTION: Value divergences across document versions flagged as conflicts
"""

import re
from datetime import datetime
from decimal import Decimal
from typing import Any

from app.models.entities import EntityType
from app.services.m1_extraction.normalizer import normalize_mention

# Suffix-stripped words for robust mention matching in passages
IGNORE_NAME_TOKENS = {"ltd", "limited", "pvt", "private", "the", "and", "&", "company"}

# Positive relation cues per closed relation set
RELATION_CUES: dict[str, list[str]] = {
    "SUBSIDIARY_OF": [
        "subsidiary",
        "wholly owned subsidiary",
        "wholly-owned subsidiary",
        "step down subsidiary",
        "step-down subsidiary",
        "subsidiaries",
        "arm of",
        "direct subsidiary",
        "indirect subsidiary",
    ],
    "PROMOTER_OF": [
        "promoter",
        "promoter group",
        "promoters of",
        "promoted by",
        "individual promoter",
        "corporate promoter",
    ],
    "OWNS": [
        "holds",
        "holding",
        "equity share capital",
        "shareholding",
        "owned by",
        "owns",
        "shares",
        "percentage of equity",
        "% of",
        "stake in",
        "beneficial owner",
        "pre-offer equity",
        "post-offer equity",
    ],
    "SUPPLIES_TO": [
        "supplier",
        "supplies",
        "vendor",
        "procurement from",
        "purchases from",
        "customer",
        "contracted by",
        "procured from",
        "raw material supplier",
    ],
    "AUDITS": [
        "statutory auditor",
        "auditor",
        "audited by",
        "chartered accountants",
        "joint auditor",
        "internal auditor",
        "independent auditor",
    ],
    "LENDS_TO": [
        "lender",
        "borrowing",
        "term loan",
        "facility provided by",
        "sanctioned by",
        "credit facility",
        "debt from",
        "credit provided by",
        "financing provided by",
        "secured loan",
        "unsecured loan",
    ],
    "REVENUE_FROM_OPERATIONS": [
        "revenue from operations",
        "income from operations",
        "revenue",
        "turnover",
        "total income",
    ],
    "PAT_NET_PROFIT": [
        "profit after tax",
        "net profit",
        "profit for the year",
        "profit for the period",
        "restated profit",
        "pat",
    ],
    "EBITDA": [
        "ebitda",
        "operating profit",
        "earnings before interest",
    ],
    "TOTAL_ASSETS": [
        "total assets",
        "assets",
    ],
    "NET_WORTH": [
        "net worth",
        "total equity",
        "shareholders' funds",
    ],
    "TOTAL_DEBT": [
        "total debt",
        "total borrowings",
        "borrowings",
    ],
}

# Negation guards: if any of these match the relation context, block acceptance
NEGATION_GUARDS: list[str] = [
    "not a subsidiary",
    "ceased to be",
    "is not a promoter",
    "no longer a",
    "not an auditor",
    "terminated as",
    "neither a",
    "never been",
    "no shareholding",
    "does not hold",
    "ceased to hold",
    "not affiliated",
    "disinvested",
    "relinquished",
]


def check_entity_evidence(
    subject_names: list[str],
    object_names: list[str],
    quote: str,
    is_numeric_only: bool = False,
) -> tuple[bool, dict[str, Any]]:
    """Checks that subject and object (or subject + numeric target) appear in the quote."""
    if not quote:
        return False, {"reason": "EMPTY_QUOTE"}

    norm_quote = normalize_mention(quote).normalized_text

    def _matches_any(names: list[str]) -> tuple[bool, str | None]:
        for name in names:
            if not name:
                continue
            norm_name = normalize_mention(name).normalized_text
            if not norm_name:
                continue
            # Check exact normalized match
            if norm_name in norm_quote:
                return True, name
            # Check significant core words (e.g. "Acme Corp" in "Acme Corp Limited")
            core_tokens = [w for w in norm_name.split() if w not in IGNORE_NAME_TOKENS]
            if core_tokens and " ".join(core_tokens) in norm_quote:
                return True, name
        return False, None

    subj_found, matched_subj = _matches_any(subject_names)
    obj_found, matched_obj = _matches_any(object_names) if object_names else (False, None)

    detail = {
        "subject_found": subj_found,
        "matched_subject": matched_subj,
        "object_found": obj_found,
        "matched_object": matched_obj,
    }

    if not subj_found:
        detail["failure_reason"] = "SUBJECT_NOT_IN_QUOTE"
        return False, detail

    if not is_numeric_only and object_names and not obj_found:
        detail["failure_reason"] = "OBJECT_NOT_IN_QUOTE"
        return False, detail

    return True, detail


def check_relation_support(relation_type: str, quote: str) -> tuple[bool, dict[str, Any]]:
    """Verifies that the quote states the relation and contains no negation."""
    if not quote:
        return False, {"reason": "EMPTY_QUOTE"}

    norm_quote = quote.lower()

    # 1. Check for negation
    for neg in NEGATION_GUARDS:
        if neg in norm_quote:
            return False, {
                "reason": "NEGATION_DETECTED",
                "matched_negation": neg,
            }

    # 2. Check for relation positive cues (longest first)
    cues = sorted(RELATION_CUES.get(relation_type, []), key=len, reverse=True)
    matched_cue: str | None = None
    for cue in cues:
        if cue in norm_quote:
            matched_cue = cue
            break

    if not matched_cue:
        return False, {
            "reason": "NO_RELATION_CUE",
            "relation_type": relation_type,
            "expected_cues": cues[:4],
        }

    return True, {"matched_cue": matched_cue}


def check_type_constraint(
    subject_type: EntityType | str | None,
    relation_type: str,
    object_type: EntityType | str | None,
) -> tuple[bool, dict[str, Any]]:
    """Validates domain ontology type combinations."""
    subj = subject_type.value if isinstance(subject_type, EntityType) else str(subject_type or "")
    obj = object_type.value if isinstance(object_type, EntityType) else str(object_type or "")

    # Hard constraints from Part B & A6
    if relation_type == "SUBSIDIARY_OF":
        # A person cannot be object or subject of SUBSIDIARY_OF
        if obj == EntityType.PERSON or subj == EntityType.PERSON:
            return False, {
                "reason": "PERSON_CANNOT_BE_SUBSIDIARY",
                "subject_type": subj,
                "object_type": obj,
            }
        # Only COMPANY -> COMPANY or ORG -> COMPANY
        if obj not in (EntityType.COMPANY, EntityType.ORG, ""):
            return False, {"reason": "INVALID_SUBSIDIARY_PARENT_TYPE", "object_type": obj}

    if relation_type == "PROMOTER_OF":
        # A company cannot be promoter of a person
        if subj == EntityType.COMPANY and obj == EntityType.PERSON:
            return False, {
                "reason": "COMPANY_CANNOT_BE_PROMOTER_OF_PERSON",
                "subject_type": subj,
                "object_type": obj,
            }

    metric_relations = {
        "REVENUE_FROM_OPERATIONS",
        "PAT_NET_PROFIT",
        "EBITDA",
        "TOTAL_ASSETS",
        "NET_WORTH",
        "TOTAL_DEBT",
    }
    if relation_type in metric_relations:
        # A person cannot be the subject of corporate financial metrics
        if subj == EntityType.PERSON:
            return False, {
                "reason": "PERSON_CANNOT_HAVE_FINANCIAL_METRIC",
                "subject_type": subj,
                "relation_type": relation_type,
            }

    return True, {"subject_type": subj, "object_type": obj}


def check_numeric_consistency(
    value_numeric: Decimal | None,
    unit: str | None,
    quote: str,
    existing_ownership_sum: Decimal = Decimal("0"),
) -> tuple[bool, dict[str, Any]]:
    """Validates that numerical values match evidence, ranges, and ownership constraints."""
    if value_numeric is None:
        return True, {"note": "NON_NUMERIC_FACT"}

    # 1. Percentage Bounds: [0, 100]
    is_percent = unit and ("%" in unit or "percent" in unit.lower())
    if is_percent:
        if value_numeric < Decimal("0") or value_numeric > Decimal("100"):
            return False, {
                "reason": "PERCENTAGE_OUT_OF_BOUNDS",
                "value": str(value_numeric),
            }

        # 2. Cumulative Ownership check for the same entity in the same period
        if existing_ownership_sum + value_numeric > Decimal("100.0001"):
            return False, {
                "reason": "OWNERSHIP_SUM_EXCEEDS_100",
                "existing_sum": str(existing_ownership_sum),
                "new_value": str(value_numeric),
                "total": str(existing_ownership_sum + value_numeric),
            }

    # 3. Numeric Presence in Quote Text
    # Check for raw string, commas, or scaled representations
    raw_s = str(value_numeric)
    val_str = raw_s.rstrip("0").rstrip(".") if "." in raw_s else raw_s
    clean_quote = quote.replace(",", "")

    # Look for exact value or formatted string in quote
    val_regex = re.compile(r"\b" + re.escape(val_str) + r"\b")
    if not val_regex.search(clean_quote) and val_str not in clean_quote:
        # Check integer representation if decimal ended with .00
        int_str = str(int(value_numeric)) if value_numeric == int(value_numeric) else None
        if not int_str or int_str not in clean_quote:
            return False, {
                "reason": "NUMBER_NOT_IN_QUOTE",
                "searched_value": val_str,
            }

    # 4. Unit / Scale Consistency Check (lakh vs crore vs percent)
    if unit:
        unit_lower = unit.lower()
        clean_lower = clean_quote.lower()
        if "lakh" in unit_lower and "crore" in clean_lower and "lakh" not in clean_lower:
            return False, {
                "reason": "UNIT_SCALING_MISMATCH",
                "candidate_unit": unit,
                "quote_indicates": "crore",
            }
        if "crore" in unit_lower and "lakh" in clean_lower and "crore" not in clean_lower:
            return False, {
                "reason": "UNIT_SCALING_MISMATCH",
                "candidate_unit": unit,
                "quote_indicates": "lakh",
            }
        if "%" in unit and "%" not in clean_quote and "percent" not in clean_lower:
            return False, {
                "reason": "UNIT_PERCENT_MISMATCH",
                "candidate_unit": unit,
            }

    return True, {"verified_value": str(value_numeric), "unit": unit}


def check_temporal_consistency(
    period: str | None,
    filing_date: datetime | str | None,
    basis: str | None = None,
) -> tuple[bool, dict[str, Any]]:
    """Validates period syntax and ensures non-projected periods do not exceed filing date."""
    if not period:
        return True, {"note": "NO_PERIOD_SPECIFIED"}

    norm_period = period.strip().upper()

    # If basis states projection/estimate, future periods are permissible
    is_projected = False
    if basis:
        basis_lower = basis.lower()
        if any(term in basis_lower for term in ("projected", "estimate", "forward", "target")):
            is_projected = True

    # Parse standard Indian fiscal period formats (FY2025, FY24-25, FY24, March 31, 2024)
    year_match = re.search(r"(20[2-9][0-9])", norm_period)
    if year_match:
        period_year = int(year_match.group(1))
        # Filing reference year
        f_year = 2026
        if isinstance(filing_date, datetime):
            f_year = filing_date.year
        elif isinstance(filing_date, str) and len(filing_date) >= 4:
            f_year = int(filing_date[:4])

        if period_year > f_year and not is_projected:
            return False, {
                "reason": "FUTURE_PERIOD_WITHOUT_PROJECTION",
                "period_year": period_year,
                "filing_year": f_year,
            }

    return True, {"period": period, "is_projected": is_projected}


def check_conflict_detection(
    candidate_val: Decimal | None,
    candidate_version_id: str,
    matching_existing_facts: list[Any],
) -> tuple[bool, dict[str, Any]]:
    """Detects value divergences across different document versions for the same fact tuple."""
    if not matching_existing_facts:
        return True, {"status": "NO_PREVIOUS_FACT"}

    for ex in matching_existing_facts:
        # Check if values differ across document versions
        if ex.version_id != candidate_version_id:
            if ex.value_numeric is not None and candidate_val is not None:
                if ex.value_numeric != candidate_val:
                    return False, {
                        "reason": "CONFLICT_VALUE_DIVERGENCE",
                        "existing_fact_id": ex.fact_id,
                        "existing_version_id": ex.version_id,
                        "existing_value": str(ex.value_numeric),
                        "candidate_value": str(candidate_val),
                    }

    return True, {"status": "NO_CONFLICT"}
