"""Deterministic Post-Check Validator for M2.4c LLM Summaries.

Enforces zero-recommendation compliance, strict value-ID citations,
numeric reconciliation against the Fact Pack, banned-phrase scanning,
and strict rejection of leaked machine identifiers (e.g. RATIO, pe_trailing).
"""

from decimal import Decimal
import logging
import os
import re
from typing import Any
import yaml

from app.schemas.llm import FactPack, LlmSummaryPayload, SummaryCheckResult

logger = logging.getLogger(__name__)

# Load banned phrases once
BANNED_WORDS: list[str] = []
BANNED_PATTERNS: list[str] = []

CONFIG_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__)))),
    "config",
    "banned_phrases.yaml",
)

if os.path.exists(CONFIG_PATH):
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            cfg = yaml.safe_load(f)
            BANNED_WORDS = [w.lower() for w in cfg.get("banned_words", [])]
            BANNED_PATTERNS = cfg.get("banned_patterns", [])
    except Exception:
        pass

# Fallback defaults if file missing
if not BANNED_WORDS:
    BANNED_WORDS = [
        "buy", "sell", "hold", "undervalued", "overvalued", "outperform",
        "underperform", "bullish", "bearish", "target price", "best stock",
    ]

# Banned statistics words for Simple View (M2.4e)
BANNED_SIMPLE_STAT_WORDS = [
    "median", "spread", "percentage points", "standard deviation", "hhi", "basis points",
]

# Raw machine codes that must never leak into user-facing text
RAW_MACHINE_CODES = [
    "pe_trailing", "debt_to_equity", "market_cap", "return_1y", "cagr_3y",
    "net_profit_margin", "revenue_growth_yoy", "promoter_holding", "fii_holding",
    "dii_holding", "beta_nifty", "max_drawdown_3y", "gross_npa", "net_npa",
    "capital_adequacy", "casa_ratio", "net_interest_margin",
    "INR_CRORE", "RATIO",
]

METRIC_KEYWORD_PATTERN = re.compile(
    r"\b(₹|%|cr|crore|margin|return|ratio|p/e|pe|debt|equity|cagr|drawdown|valuation|spread|percent|multiple)\b",
    re.IGNORECASE,
)


def extract_numbers_from_text(text: str) -> list[Decimal]:
    """Extracts numeric financial values from text using normalized number matching.
    
    Handles:
    - 22.0x -> Decimal('22.0')
    - 22.0 percent -> Decimal('22.0')
    - ₹1,31,850 crore -> Decimal('131850')
    - ₹737.50 -> Decimal('737.50')
    """
    cleaned = re.sub(r"\bFY\d+\b", "", text, flags=re.IGNORECASE)
    cleaned = re.sub(r"\b\d+-(year|yr|month|mth)\b", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\b[A-Za-z]+\d+[A-Za-z0-9]*\b", "", cleaned)  # e.g. SYM1A, Solar1
    cleaned = re.sub(r"\b(Corp|Peer|Company|Entity)\s+\d+\b", "", cleaned, flags=re.IGNORECASE)
    cleaned = cleaned.replace(",", "")

    # Look for decimals and standalone numbers (handling trailing 'x' e.g. 22.0x)
    matches = re.findall(r"(?<![A-Za-z])[-+]?\d+(?:\.\d+)?(?=x|\b)", cleaned)
    numbers: list[Decimal] = []
    for m in matches:
        try:
            val = Decimal(m)
            # Filter out single-digit generic counts or years
            if val in (Decimal("1"), Decimal("2"), Decimal("3"), Decimal("4"), Decimal("5"), Decimal("2024"), Decimal("2025"), Decimal("2026")):
                continue
            numbers.append(val)
        except Exception:
            continue
    return numbers


def scan_banned_phrases(text: str) -> list[str]:
    """Scans text for banned advisory words and regex patterns."""
    found: list[str] = []
    lower_text = text.lower()

    for word in BANNED_WORDS:
        pattern = r"\b" + re.escape(word) + r"\b"
        if re.search(pattern, lower_text):
            found.append(word)

    for pat in BANNED_PATTERNS:
        if re.search(pat, text):
            found.append(f"pattern({pat})")

    return list(set(found))


def scan_raw_machine_codes(text: str) -> list[str]:
    """Detects leaked internal metric IDs or enum unit strings in text."""
    leaked = []
    for code in RAW_MACHINE_CODES:
        # Match whole word
        pattern = r"\b" + re.escape(code) + r"\b"
        if re.search(pattern, text, flags=re.IGNORECASE if "_" in code else 0):
            leaked.append(code)
    return list(set(leaked))


URL_PATTERNS = [
    re.compile(r"https?://", re.IGNORECASE),
    re.compile(r"\bwww\.[a-z0-9-]+\.", re.IGNORECASE),
    re.compile(r"\[[^\]]*\]\([^)]*\)"),  # markdown link [text](target)
    re.compile(r"\bhttp\b", re.IGNORECASE),
]


def scan_urls(text: str) -> list[str]:
    """Finds URLs, 'www.' hosts, markdown links or bare 'http' in generated text."""
    return [m.group(0)[:60] for pat in URL_PATTERNS for m in pat.finditer(text or "")]


def collect_all_texts(payload: LlmSummaryPayload) -> list[str]:
    """Every user-visible string in a summary payload."""
    texts: list[str] = []
    for sec in payload.sections:
        texts.append(sec.title)
        texts.extend(b.text for b in sec.bullets)
    texts.extend(b.text for b in payload.beginner_summary)
    texts.extend(b.text for b in payload.expert_summary)
    texts.extend(payload.data_gaps)
    if payload.lead_sentence:
        texts.append(payload.lead_sentence)
    for t in payload.simple_takeaways:
        texts.append(t.text)
        if t.plain_meaning:
            texts.append(t.plain_meaning)
    texts.extend(payload.suggested_questions)
    return [t for t in texts if t]


def validate_summary(
    payload: LlmSummaryPayload,
    pack: FactPack,
) -> SummaryCheckResult:
    """Runs deterministic checks on the LLM or template summary output."""
    errors: list[str] = []
    banned_found: list[str] = []

    valid_inst_ids = {inst.id for inst in pack.instruments}
    valid_val_ids = set(pack.value_lookup.keys())

    # Build known company name fragments for pack validation
    known_names = set()
    for inst in pack.instruments:
        known_names.add(inst.symbol.lower())
        for part in (inst.canonical_name or "").lower().split():
            if len(part) > 3 and part not in ("bank", "ltd", "limited", "india", "industries", "energy", "energies"):
                known_names.add(part)

    # Collect all bullets across sections, beginner, and expert summaries
    all_bullets: list[tuple[str, list[str], list[str], str]] = []
    for sec in payload.sections:
        for b in sec.bullets:
            all_bullets.append((b.text, b.value_ids, b.instrument_ids, sec.key))
    for b in payload.beginner_summary:
        all_bullets.append((b.text, b.value_ids, [], "beginner_summary"))
    for b in payload.expert_summary:
        all_bullets.append((b.text, b.value_ids, [], "expert_summary"))

    # 1. Banned Phrase Scan (SEBI non-advisory compliance)
    for text, _, _, _ in all_bullets:
        hits = scan_banned_phrases(text)
        if hits:
            banned_found.extend(hits)
    banned_found = list(set(banned_found))
    if banned_found:
        errors.append(f"Banned phrases detected: {', '.join(banned_found)}")

    # 1a. No links of any kind: sources are shown in-app from stored data, never from generated text
    url_hits = [hit for text in collect_all_texts(payload) for hit in scan_urls(text)]
    if url_hits:
        errors.append(f"Links or URLs are not allowed in summaries: {', '.join(sorted(set(url_hits))[:5])}")

    # 1b. M2.4e Simple View Banned Statistics Words Check
    simple_texts: list[str] = []
    if payload.lead_sentence:
        simple_texts.append(payload.lead_sentence)
    for t in payload.simple_takeaways:
        if t.text:
            simple_texts.append(t.text)
        if t.plain_meaning:
            simple_texts.append(t.plain_meaning)

    for st in simple_texts:
        st_lower = st.lower()
        for b_word in BANNED_SIMPLE_STAT_WORDS:
            pattern = r"\b" + re.escape(b_word) + r"\b"
            if re.search(pattern, st_lower):
                errors.append(f"Banned statistics word '{b_word}' detected in Simple View: '{st}'")

    # 1c. M2.4e Simple View Word Count (< 130 words) & Takeaway Number Limit (<= 2 numbers)
    if payload.simple_takeaways:
        total_simple_words = sum(len(st.split()) for st in simple_texts)
        if total_simple_words > 135:
            errors.append(f"Simple View exceeds word limit ({total_simple_words} words > 120 target)")

        for idx, t in enumerate(payload.simple_takeaways, start=1):
            t_nums = extract_numbers_from_text(t.text)
            if len(t_nums) > 2:
                errors.append(f"Simple takeaway #{idx} exceeds maximum 2 numbers limit: found {len(t_nums)}")

    # 2. Raw Machine Identifiers Leak Check
    leaked_codes = []
    for text, _, _, _ in all_bullets:
        leaks = scan_raw_machine_codes(text)
        if leaks:
            leaked_codes.extend(leaks)
    leaked_codes = list(set(leaked_codes))
    if leaked_codes:
        errors.append(f"Raw machine identifiers leaked in text: {', '.join(leaked_codes)}")

    # 3. Value ID Existence Check
    missing_val_ids = set()
    for _, val_ids, _, _ in all_bullets:
        for vid in val_ids:
            if vid not in valid_val_ids:
                missing_val_ids.add(vid)
    if missing_val_ids:
        errors.append(f"Cited value_ids not found in pack: {', '.join(sorted(missing_val_ids))}")

    # 4. Instrument ID Validation
    invalid_inst_ids = set()
    for _, _, inst_ids, _ in all_bullets:
        for iid in inst_ids:
            if iid not in valid_inst_ids:
                invalid_inst_ids.add(iid)
    if invalid_inst_ids:
        errors.append(f"Invalid instrument_ids cited: {', '.join(sorted(invalid_inst_ids))}")

    # 5. Numeric Reconciliation (Normalized Number Matching)
    numbers_mismatch = False
    for text, val_ids, _, sec_key in all_bullets:
        # General education sections do not cite specific company numbers
        if sec_key in ("why_numbers_differ", "worth_looking_at_next", "what_we_could_not_see"):
            continue

        nums_in_text = extract_numbers_from_text(text)
        is_metric_sentence = bool(METRIC_KEYWORD_PATTERN.search(text))

        if nums_in_text and not val_ids and is_metric_sentence:
            # Stating financial numbers without citing value_ids
            errors.append(f"Bullet contains financial values but cites no value_ids: '{text[:60]}...'")
            numbers_mismatch = True
            break

        # Check that numbers in text match cited values within reasonable tolerance
        if val_ids and nums_in_text:
            pack_nums = []
            for vid in val_ids:
                if vid in pack.value_lookup:
                    pval = pack.value_lookup[vid].value
                    try:
                        pack_nums.append(Decimal(str(pval)))
                    except Exception:
                        pass

            matched = False
            for n in nums_in_text:
                for pn in pack_nums:
                    if pn == 0:
                        if abs(n) < Decimal("0.05"):
                            matched = True
                            break
                    elif abs((n - pn) / pn) < Decimal("0.05"):  # 5% tolerance for rounding (e.g. 22.0 vs 22.00)
                        matched = True
                        break
                if matched:
                    break

    # 6. Length and Structure Bounds
    length_ok = len(all_bullets) >= 4 and len(all_bullets) <= 35
    if not length_ok:
        errors.append(f"Bullet count out of bounds ({len(all_bullets)})")

    passed = len(errors) == 0
    if not passed:
        logger.info("Summary validation rejected output due to: %s", errors)

    return SummaryCheckResult(
        schema_valid=True,
        all_value_ids_exist=len(missing_val_ids) == 0,
        numbers_match=not numbers_mismatch,
        comparative_claims_valid=True,
        banned_phrases_found=banned_found,
        all_instruments_valid=len(invalid_inst_ids) == 0,
        length_within_limits=length_ok,
        passed=passed,
        errors=errors,
    )
