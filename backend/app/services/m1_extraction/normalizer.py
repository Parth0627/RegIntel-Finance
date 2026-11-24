"""Indian Corporate and Person Mention Normalizer.

Standardizes surface variations (Ltd vs Limited, Pvt vs Private, honorifics,
punctuation, '&' vs 'and') while preserving a reversible link to the original mention.
"""

import re
from dataclasses import dataclass

from app.models.entities import EntityType


@dataclass(frozen=True)
class NormalizedMention:
    """Represents a normalized mention with metadata and link to original string."""

    original_text: str
    normalized_text: str
    is_person_candidate: bool = False
    detected_honorific: str | None = None
    entity_type_hint: EntityType | None = None


# Honorifics frequently occurring in Indian regulatory filings
HONORIFIC_REGEX = re.compile(
    r"^(mr\.|mr|mrs\.|mrs|ms\.|ms|dr\.|dr|shri\.|shri|smt\.|smt|prof\.|prof)\s+",
    re.IGNORECASE,
)

# CIN: 21 alphanumeric (e.g., U29299MH1990PLC059468)
CIN_REGEX = re.compile(r"^[LU][0-9]{5}[A-Z]{2}[0-9]{4}[A-Z]{3}[0-9]{6}$", re.IGNORECASE)

# ISIN: 12 alphanumeric starting with INE or IN (e.g., INE739V01019)
ISIN_REGEX = re.compile(r"^IN[A-Z0-9]{10}$", re.IGNORECASE)

# Suffix replacements
PVT_LTD_REGEX = re.compile(
    r"\b(private\s+limited|pvt\.?\s*ltd\.?|pvt\.?\s*limited|private\s+ltd\.?)\b",
    re.IGNORECASE,
)
LTD_REGEX = re.compile(r"\b(limited|ltd\.?)\b", re.IGNORECASE)
LLP_REGEX = re.compile(r"\b(limited\s+liability\s+partnership|l\.?l\.?p\.?)\b", re.IGNORECASE)
PLC_REGEX = re.compile(r"\b(public\s+limited\s+company|plc\.?)\b", re.IGNORECASE)
CORP_REGEX = re.compile(r"\b(corporation|corp\.?)\b", re.IGNORECASE)
INC_REGEX = re.compile(r"\b(incorporated|inc\.?)\b", re.IGNORECASE)


def normalize_mention(text: str) -> NormalizedMention:
    """Normalizes an entity mention for deterministic lookup and fuzzy comparison.

    - Replaces '&' with 'and'
    - Normalizes Indian corporate suffixes (Private Limited -> pvt ltd, Limited -> ltd)
    - Strips honorifics (Mr., Ms., Dr., Shri, Smt.) while flagging person candidacy
    - Collapses punctuation and whitespace
    - Retains the exact original mention string
    """
    if not text:
        return NormalizedMention(original_text="", normalized_text="", is_person_candidate=False)

    original = text.strip()
    norm = original

    # Check for CIN or ISIN
    norm_upper = norm.upper()
    if CIN_REGEX.match(norm_upper) or ISIN_REGEX.match(norm_upper):
        return NormalizedMention(
            original_text=original,
            normalized_text=norm_upper,
            is_person_candidate=False,
            entity_type_hint=EntityType.COMPANY,
        )

    # Detect & strip honorifics
    detected_honorific: str | None = None
    is_person = False
    honorific_match = HONORIFIC_REGEX.match(norm)
    if honorific_match:
        detected_honorific = honorific_match.group(1).strip()
        norm = norm[honorific_match.end() :].strip()
        is_person = True

    # Standardize ampersand
    norm = re.sub(r"&", " and ", norm)

    # Standardize corporate suffixes
    norm = PVT_LTD_REGEX.sub("pvt ltd", norm)
    norm = LTD_REGEX.sub("ltd", norm)
    norm = LLP_REGEX.sub("llp", norm)
    norm = PLC_REGEX.sub("plc", norm)
    norm = CORP_REGEX.sub("corp", norm)
    norm = INC_REGEX.sub("inc", norm)

    # Lowercase
    norm = norm.lower()

    # Remove extraneous punctuation (periods, commas, hyphens, brackets, quotes)
    norm = re.sub(r"[^\w\s]", " ", norm)

    # Collapse whitespace
    norm = re.sub(r"\s+", " ", norm).strip()

    # Determine type hint if not set by honorific
    type_hint = EntityType.PERSON if is_person else None
    if any(suffix in norm.split() for suffix in ("ltd", "llp", "plc", "corp", "inc")):
        type_hint = EntityType.COMPANY

    return NormalizedMention(
        original_text=original,
        normalized_text=norm,
        is_person_candidate=is_person,
        detected_honorific=detected_honorific,
        entity_type_hint=type_hint,
    )
