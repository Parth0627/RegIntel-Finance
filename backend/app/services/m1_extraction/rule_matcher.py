import re
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from typing import Any


@dataclass
class EntityMention:
    """An extracted entity mention with character offsets and provenance."""

    text: str
    label: str
    start_char: int
    end_char: int
    value_numeric: Decimal | None = None
    unit: str | None = None
    period: str | None = None
    chunk_id: str | None = None
    page_number: int | None = None
    block_id: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


# Official spaCy EntityRuler pattern schema definitions
SPACY_ENTITY_RULER_PATTERNS = [
    # Indian Corporate entity mentions with common suffixes
    {
        "label": "ORG",
        "pattern": [
            {"TEXT": {"REGEX": r"^[A-Z][A-Za-z0-9&.,\'-]+$"}},
            {"OP": "+"},
            {"LOWER": {"IN": ["ltd", "ltd.", "limited", "llp", "holdings"]}},
        ],
        "id": "indian_corporate_suffix",
    },
    {
        "label": "ORG",
        "pattern": [
            {"TEXT": {"REGEX": r"^[A-Z][A-Za-z0-9&.,\'-]+$"}},
            {"OP": "+"},
            {"LOWER": "private"},
            {"LOWER": {"IN": ["ltd", "ltd.", "limited"]}},
        ],
        "id": "indian_pvt_ltd",
    },
    # CIN (Corporate Identification Number - 21 characters:
    # U/L + 5 digits + 2 chars + 4 digits + 3 chars + 6 digits)
    {
        "label": "CIN",
        "pattern": [{"TEXT": {"REGEX": r"^[LUlu]\d{5}[A-Za-z]{2}\d{4}[A-Za-z]{3}\d{6}$"}}],
        "id": "mca_cin",
    },
    # ISIN (International Securities Identification Number - 12 characters:
    # INE + 8 alphanumeric + 1 check digit)
    {
        "label": "ISIN",
        "pattern": [{"TEXT": {"REGEX": r"^INE[0-9A-Z]{8}[0-9]$"}}],
        "id": "sebi_isin",
    },
    # Percent patterns
    {
        "label": "PERCENT",
        "pattern": [{"TEXT": {"REGEX": r"^\d+(?:\.\d+)?%$"}}],
        "id": "percent_token",
    },
    # Fiscal period patterns
    {
        "label": "FISCAL_PERIOD",
        "pattern": [{"TEXT": {"REGEX": r"^FY(?:20)?\d{2}(?:-\d{2,4})?$"}}],
        "id": "fiscal_year",
    },
]


# Regex patterns for deterministic rule extraction
CIN_REGEX = re.compile(r"\b([LUlu]\d{5}[A-Za-z]{2}\d{4}[A-Za-z]{3}\d{6})\b")
ISIN_REGEX = re.compile(r"\b(INE[0-9A-Z]{8}[0-9])\b")

PERCENT_REGEX = re.compile(r"\b(\d+(?:\.\d+)?)\s*%", re.IGNORECASE)

# Indian currency / amounts (crore, lakh, million, billion)
AMOUNT_REGEX = re.compile(
    r"(?:(?:Rs\.?|INR|₹)\s*)?\b(\d+(?:,\d+)*(?:\.\d+)?)\s*(crores?|lakhs?|cr\.?|millions?|billions?)\b",
    re.IGNORECASE,
)
CURRENCY_EXACT_REGEX = re.compile(
    r"(?:Rs\.?|INR|₹)\s*\b(\d+(?:,\d+)*(?:\.\d+)?)\b",
    re.IGNORECASE,
)

# Fiscal period patterns (FY2024-25, FY 2024, March 31, 2025)
PERIOD_REGEX = re.compile(
    r"\b(FY\s*20\d{2}(?:-\d{2,4})?|(?:March|December|September|June)\s+31,\s*20\d{2}|as\s+at\s+(?:March|December|September|June)\s+31,\s*20\d{2})\b",
    re.IGNORECASE,
)

# Indian corporate names with suffixes: Limited, Ltd., Private Limited, Pvt Ltd, LLP, Holdings
CORPORATE_NAME_REGEX = re.compile(
    r"\b([A-Z][A-Za-z0-9&.,\'-]+(?:\s+[A-Z][A-Za-z0-9&.,\'-]+)*\s+"
    r"(?:Private\s+Limited|Pvt\.?\s+Ltd\.?|Limited|Ltd\.?|LLP|Holdings))\b",
    re.IGNORECASE,
)


def parse_numeric_decimal(raw_val: str, multiplier_word: str | None = None) -> Decimal | None:
    """Parse raw numeric strings and Indian units into an exact Python Decimal.

    Handles commas ('1,250.50'), crore (× 10,000,000), lakh (× 100,000),
    million (× 1,000,000), billion (× 1,000,000,000).
    """
    cleaned = raw_val.replace(",", "").strip()
    try:
        dec = Decimal(cleaned)
    except (InvalidOperation, TypeError):
        return None

    if not multiplier_word:
        return dec

    word = multiplier_word.lower().rstrip(".")
    if word in ("crore", "crores", "cr"):
        return dec * Decimal("10000000")
    elif word in ("lakh", "lakhs"):
        return dec * Decimal("100000")
    elif word in ("million", "millions"):
        return dec * Decimal("1000000")
    elif word in ("billion", "billions"):
        return dec * Decimal("1000000000")

    return dec


class IndianCorporateRuleMatcher:
    """Extracts typed corporate entity mentions and numerical facts using rule patterns."""

    def __init__(self) -> None:
        self.spacy_patterns = SPACY_ENTITY_RULER_PATTERNS

    def extract_mentions(
        self,
        text: str,
        chunk_id: str | None = None,
        page_number: int | None = None,
        block_id: str | None = None,
    ) -> list[EntityMention]:
        """Extract all rule-based corporate mentions from text with character offsets."""
        mentions: list[EntityMention] = []

        # 1. Corporate Names
        for m in CORPORATE_NAME_REGEX.finditer(text):
            mentions.append(
                EntityMention(
                    text=m.group(1),
                    label="COMPANY",
                    start_char=m.start(1),
                    end_char=m.end(1),
                    chunk_id=chunk_id,
                    page_number=page_number,
                    block_id=block_id,
                )
            )

        # 2. CIN Regex
        for m in CIN_REGEX.finditer(text):
            mentions.append(
                EntityMention(
                    text=m.group(1),
                    label="CIN",
                    start_char=m.start(1),
                    end_char=m.end(1),
                    chunk_id=chunk_id,
                    page_number=page_number,
                    block_id=block_id,
                )
            )

        # 3. ISIN Regex
        for m in ISIN_REGEX.finditer(text):
            mentions.append(
                EntityMention(
                    text=m.group(1),
                    label="ISIN",
                    start_char=m.start(1),
                    end_char=m.end(1),
                    chunk_id=chunk_id,
                    page_number=page_number,
                    block_id=block_id,
                )
            )

        # 4. Percentages
        for m in PERCENT_REGEX.finditer(text):
            val_dec = parse_numeric_decimal(m.group(1))
            mentions.append(
                EntityMention(
                    text=m.group(0),
                    label="PERCENT",
                    start_char=m.start(0),
                    end_char=m.end(0),
                    value_numeric=val_dec,
                    unit="%",
                    chunk_id=chunk_id,
                    page_number=page_number,
                    block_id=block_id,
                )
            )

        # 5. Amounts (Crore, Lakh, Million, etc.)
        for m in AMOUNT_REGEX.finditer(text):
            num_str = m.group(1)
            unit_word = m.group(2)
            val_dec = parse_numeric_decimal(num_str, unit_word)
            mentions.append(
                EntityMention(
                    text=m.group(0),
                    label="MONEY",
                    start_char=m.start(0),
                    end_char=m.end(0),
                    value_numeric=val_dec,
                    unit=f"INR {unit_word.lower()}",
                    chunk_id=chunk_id,
                    page_number=page_number,
                    block_id=block_id,
                )
            )

        # 6. Fiscal Periods
        for m in PERIOD_REGEX.finditer(text):
            mentions.append(
                EntityMention(
                    text=m.group(1),
                    label="FISCAL_PERIOD",
                    start_char=m.start(1),
                    end_char=m.end(1),
                    period=m.group(1),
                    chunk_id=chunk_id,
                    page_number=page_number,
                    block_id=block_id,
                )
            )

        # Sort mentions by character start position
        mentions.sort(key=lambda x: (x.start_char, x.end_char))
        return mentions
