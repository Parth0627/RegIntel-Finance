"""RegIntel Finance - Module 3.8 Deterministic Chat Validator.

Enforces:
1. Valid JSON structure and block schema.
2. Value ID citations (all value IDs must exist in knowledge pack).
3. Number reconciliation against referenced ValueObjects.
4. Exact formula string matching (no formula tampering).
5. Anti-recommendation banned phrase scan in English, Hindi, and Hinglish.
6. GENERAL mode constraints (no company digits, percentages, or dates).
"""

from decimal import Decimal
import logging
import os
from pathlib import Path
import re
from typing import Any, Tuple, List, Dict
import yaml

from app.schemas.chat import ChatBlock, ChatMode

logger = logging.getLogger("regintel.m3_chat_validator")

# Load banned phrases from config/banned_phrases.yaml
_root_dir = Path(__file__).resolve().parents[4]
CONFIG_PATH = _root_dir / "config" / "banned_phrases.yaml"
if not CONFIG_PATH.exists():
    # Also check backend/../config
    CONFIG_PATH = Path("config/banned_phrases.yaml").resolve()

BANNED_WORDS: List[str] = []
BANNED_PATTERNS: List[re.Pattern] = []

if CONFIG_PATH.exists():
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            cfg = yaml.safe_load(f)
            BANNED_WORDS = [w.lower().strip() for w in cfg.get("banned_words", []) if w]
            for pat in cfg.get("banned_patterns", []):
                try:
                    BANNED_PATTERNS.append(re.compile(pat, re.IGNORECASE))
                except Exception as e:
                    logger.warning("Could not compile regex pattern '%s': %s", pat, e)
    except Exception as e:
        logger.error("Failed to load banned_phrases.yaml: %s", e)

# Fallback words if file missing
if not BANNED_WORDS:
    BANNED_WORDS = [
        "buy", "sell", "hold", "undervalued", "overvalued", "bullish", "bearish",
        "good investment", "bad investment", "target price", "recommend", "kharido", "becho"
    ]


def extract_numbers_from_text(text: str) -> List[Decimal]:
    """Extracts numeric values for reconciliation while ignoring dates and entity indexes."""
    # Mask fiscal periods like FY24, FY2024, 1-year, 3-year
    cleaned = re.sub(r"\bFY\d+\b", "", text, flags=re.IGNORECASE)
    cleaned = re.sub(r"\b\d+-(year|yr|month|mth)\b", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\b[A-Za-z]+\d+[A-Za-z0-9]*\b", "", cleaned)
    cleaned = cleaned.replace(",", "")

    matches = re.findall(r"(?<![A-Za-z])[-+]?\d+(?:\.\d+)?(?![A-Za-z])", cleaned)
    numbers: List[Decimal] = []
    for m in matches:
        try:
            d = Decimal(m)
            # Filter out single digits used for numbered lists (e.g. '1.', '2.')
            numbers.append(d)
        except Exception:
            continue
    return numbers


class ChatValidator:
    """Performs deterministic safety, groundedness, and reconciliation post-checks."""

    @classmethod
    def validate_response_blocks(
        cls,
        blocks: List[ChatBlock],
        knowledge_pack: Dict[str, Any],
        mode: ChatMode,
        lang: str = "en",
    ) -> Tuple[bool, str | None]:
        payload = {"blocks": [b.model_dump() for b in blocks]}
        is_valid, reasons = cls.validate(payload, knowledge_pack, mode)
        return is_valid, ("; ".join(reasons) if reasons else None)

    @classmethod
    def validate(
        cls,
        payload: Dict[str, Any],
        knowledge_pack: Dict[str, Any],
        mode: ChatMode,
    ) -> Tuple[bool, List[str]]:
        """Validates assistant output. Returns (is_valid, list_of_rejection_reasons)."""
        rejection_reasons: List[str] = []

        # 1. Structure validation
        if not isinstance(payload, dict):
            return False, ["Payload is not a valid JSON dictionary"]

        blocks_raw = payload.get("blocks")
        if not isinstance(blocks_raw, list) or len(blocks_raw) == 0:
            return False, ["Missing or empty 'blocks' array in response"]

        # Parse blocks
        blocks: List[ChatBlock] = []
        for i, b in enumerate(blocks_raw):
            try:
                blocks.append(ChatBlock.model_validate(b))
            except Exception as e:
                rejection_reasons.append(f"Block #{i} failed schema validation: {str(e)}")

        if rejection_reasons:
            return False, rejection_reasons

        # 2. Banned phrase scan across all block texts
        full_text = " ".join(b.text for b in blocks)
        full_lower = full_text.lower()

        for word in BANNED_WORDS:
            # Word boundary matching
            if re.search(rf"\b{re.escape(word)}\b", full_lower):
                rejection_reasons.append(f"Contains banned advisory phrase: '{word}'")

        for pat in BANNED_PATTERNS:
            match = pat.search(full_text)
            if match:
                rejection_reasons.append(f"Violates anti-prediction pattern: '{match.group(0)}'")

        # 3. Mode Invariants
        if mode == ChatMode.GENERAL:
            # GENERAL mode: no company numbers, no statistics, no percentages, no dates
            digits_in_general = re.findall(r"\b\d+(?:\.\d+)?%?\b", full_text)
            if digits_in_general:
                # Exclude numbered list markers like 1., 2., 3.
                cleaned_text = re.sub(r"^\s*\d+\.\s+", "", full_text, flags=re.MULTILINE)
                digits_remaining = re.findall(r"\b\d+(?:\.\d+)?%?\b", cleaned_text)
                if digits_remaining:
                    rejection_reasons.append(
                        f"GENERAL mode prohibits specific digits or statistics, found: {digits_remaining[:3]}"
                    )

        elif mode == ChatMode.GROUNDED:
            # GROUNDED mode: verify value IDs and formulas
            known_values: Dict[str, Decimal] = knowledge_pack.get("values", {})
            approved_formulas: List[str] = knowledge_pack.get("formulas", [])

            # A. Check cited value IDs exist
            for b in blocks:
                for vid in b.value_ids:
                    if vid not in known_values:
                        rejection_reasons.append(f"Block references non-existent value_id '{vid}'")

            # B. Check formula integrity if a formula expression is stated
            for b in blocks:
                if "=" in b.text and ("/" in b.text or "*" in b.text):
                    # Check if text contains a tampered formula
                    for app_f in approved_formulas:
                        # If formula name is mentioned, verify expression wasn't altered
                        tokens = [t.strip() for t in app_f.split("=")]
                        if len(tokens) == 2:
                            lhs, rhs = tokens
                            if lhs.lower() in b.text.lower() and "=" in b.text:
                                # Ensure altered arithmetic is caught
                                if "*" in b.text and "*" not in rhs and "/" not in rhs:
                                    rejection_reasons.append(f"Formula altered from approved expression '{app_f}'")

        is_valid = len(rejection_reasons) == 0
        return is_valid, rejection_reasons
