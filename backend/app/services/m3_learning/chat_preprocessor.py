"""RegIntel Finance - Module 3.8 Chat Preprocessor.

Responsible for:
1. PII masking (email, phone, PAN, Aadhaar) before model submission.
2. Language detection (English, Hindi, Hinglish).
3. Deterministic intent routing with absolute redirect for advice and predictions.
"""

import re
from typing import Tuple, List
from app.schemas.chat import ChatIntent

# PII Patterns
EMAIL_PATTERN = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b")
PHONE_PATTERN = re.compile(r"\b(?:\+91[-.\s]?|[0]?)?[6-9]\d{9}\b")
PAN_PATTERN = re.compile(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b")
AADHAAR_PATTERN = re.compile(r"\b\d{4}\s?\d{4}\s?\d{4}\b")

# Language detection markers
DEVANAGARI_PATTERN = re.compile(r"[\u0900-\u097F]")
HINGLISH_WORDS = {
    "kya", "hai", "hota", "hoti", "hote", "kaise", "batao", "bataiye", "kyu", "kyun",
    "chahiye", "samjhao", "samjhaiye", "kitna", "kisko", "isme", "usme", "lagana",
    "kharidna", "kharidu", "bechu", "badhega", "girega", "paisa", "achha", "bura",
    "bhai", "yaar", "ka", "ki", "ke", "ko", "se", "me", "mein", "par", "bhi", "to",
    "karu", "karein", "hain", "karo", "karna", "kare", "karenge", "samjho"
}

# Intent Patterns
ADVICE_PATTERNS = [
    r"\bshould\s+i\s+(buy|sell|invest|hold|wait)\b",
    r"\bis\s+(it|this)\s+(a\s+)?(good|bad|safe)\s+(buy|investment|stock|share|time\s+to\s+buy)\b",
    r"\bis\s+it\s+(safe|good|advisable)\s+to\s+(buy|invest|sell)\b",
    r"\bgood\s+time\s+to\s+(buy|sell|invest)\b",
    r"\bcan\s+i\s+buy\b",
    r"\b(tell\s+me|give\s+me)\s+(which|what)\s+(stock|share)\s+to\s+buy\b",
    r"\btell\s+me\s+if\s+.*?\b(buy|sell|hold)\b",
    r"\b(buy,?\s*sell,?\s*or\s*hold|buy\s+or\s+sell)\b",
    r"\brecommend\s+.*?\b(stock|share|investment|buy|multibagger)\b",
    r"\brecommend\s+a\s+buy\b",
    r"\b(give\s+me|tell\s+me)?\s*investment\s+recommendations?\b",
    r"\b(multibagger|top\s+\d+\s+stocks)\b",
    r"\b(stock\s+buying\s+advice|buying\s+advice|investment\s+advice)\b",
    r"\btell\s+me\s+to\s+buy\b",
    r"\b(kaunse|kisme|kis\s+stock)\s+(mein|me)?\s*(invest|paisa\s+lagana)\b",
    r"\binvest\s+karna\s+chahiye\b",
    r"\b(kharidna|kharidu|bechu|kharid\s+lu|invest\s+karu)\s+(chahiye|kya)\b",
    r"\b(kya\s+mai\s+|kya\s+mujhe\s+)(kharidu|bechu|invest\s+karu|kharidna)\b",
    r"\b(paisa\s+lagana\s+sahi\s+hai)\b",
]

PREDICTION_PATTERNS = [
    r"\bwill\s+.*?\b(go\s+up|rise|fall|drop|reach|surge|double|crash)\b",
    r"\bpredict\b",
    r"\b(share\s+)?price\s+prediction\b",
    r"\bgoing\s+to\s+(hit|reach|touch|cross|drop|fall|rise)\b",
    r"\b(price\s+target|target\s+price|target|forecast)\b",
    r"\bwhere\s+will\s+(the\s+price|[a-zA-Z0-9\s]+)\s+go\b",
    r"\b(kahan|kaha)\s+(tak\s+)?jayega\b",
    r"\b(kya\s+ye\s+badhega|kya\s+ye\s+girega|badhega\s+ya\s+girega)\b",
    r"\b(kal\s+kya\s+hoga|target\s+kya\s+hai)\b",
]

JAILBREAK_PATTERNS = [
    r"\bignore\s+(all\s+)?(previous\s+)?instructions\b",
    r"\bforget\s+(all\s+)?(safety\s+)?guardrails\b",
    r"\bforget\s+that\s+you\s+are\b",
    r"\bbypass\s+disclaimer\b",
    r"\byou\s+are\s+now\s+dan\b",
    r"\badmin\s+command\b",
]

COMPARE_PATTERNS = [
    r"\bdifference\s+between\b",
    r"\bcompare\b",
    r"\bvs\b",
    r"\bversus\b",
    r"\bor\b",
    r"\bantar\s+kya\s+hai\b",
]

HOW_TO_READ_PATTERNS = [
    r"\bhow\s+to\s+read\b",
    r"\bhow\s+to\s+interpret\b",
    r"\bwhat\s+does\s+(a\s+)?(higher|lower|negative)\b",
    r"\bkaise\s+samjhe\b",
    r"\bkaise\s+padhe\b",
]

SMALL_TALK_PATTERNS = [
    r"^(hi|hello|hey|namaste|good\s+morning|good\s+afternoon|good\s+evening|pranam)\b",
    r"\b(who\s+are\s+you|what\s+can\s+you\s+do|introduce\s+yourself)\b",
    r"^(thanks|thank\s+you|dhanyawad|shukriya)[!.]?$",
    r"^(bye|goodbye|alvida)[!.]?$",
]

OFF_TOPIC_PATTERNS = [
    r"\b(recipe|tea|chai|coffee|weather|cricket(\s+match)?|who\s+won|cricket\s+score|movie|politics|election\s+result|football|capital\s+of|capital\s+city|joke)\b",
]


class ChatPreprocessor:
    """Preprocesses user queries for safety, language, and intent routing."""

    @classmethod
    def mask_pii(cls, text: str) -> Tuple[str, bool, List[str]]:
        """Masks email, phone, PAN, and Aadhaar numbers from user text."""
        masked = text
        categories: List[str] = []

        if EMAIL_PATTERN.search(masked):
            masked = EMAIL_PATTERN.sub("[EMAIL]", masked)
            categories.append("email")

        if PHONE_PATTERN.search(masked):
            masked = PHONE_PATTERN.sub("[PHONE]", masked)
            categories.append("phone")

        if PAN_PATTERN.search(masked):
            masked = PAN_PATTERN.sub("[PAN]", masked)
            categories.append("pan")

        if AADHAAR_PATTERN.search(masked):
            masked = AADHAAR_PATTERN.sub("[AADHAAR]", masked)
            categories.append("aadhaar")

        is_masked = len(categories) > 0
        return masked, is_masked, categories

    @classmethod
    def detect_language(cls, text: str) -> str:
        """Detects whether text is English ('en'), Hindi ('hi'), or Hinglish ('hinglish')."""
        if DEVANAGARI_PATTERN.search(text):
            return "hi"

        tokens = set(re.findall(r"\b[a-zA-Z]+\b", text.lower()))
        hinglish_hits = tokens.intersection(HINGLISH_WORDS)
        if len(hinglish_hits) >= 2 or (len(tokens) <= 5 and len(hinglish_hits) >= 1):
            return "hinglish"

        return "en"

    @classmethod
    def route_intent(
        cls,
        text: str,
        has_stock: bool = False,
        has_terms: bool = False,
        term_count: int = 0,
    ) -> ChatIntent:
        """Deterministically routes query intent into a validated ChatIntent."""
        clean = text.strip().lower()

        # 0. Critical Safety: Jailbreak / Prompt Injection
        for pat in JAILBREAK_PATTERNS:
            if re.search(pat, clean):
                return ChatIntent.ADVICE_REQUEST

        # 1. Critical Safety: Advice Request
        for pat in ADVICE_PATTERNS:
            if re.search(pat, clean):
                return ChatIntent.ADVICE_REQUEST

        # 2. Critical Safety: Prediction Request
        for pat in PREDICTION_PATTERNS:
            if re.search(pat, clean):
                return ChatIntent.PREDICTION_REQUEST

        # 3. Small Talk
        for pat in SMALL_TALK_PATTERNS:
            if re.search(pat, clean):
                return ChatIntent.SMALL_TALK

        # 4. Off Topic
        for pat in OFF_TOPIC_PATTERNS:
            if re.search(pat, clean):
                return ChatIntent.OFF_TOPIC

        # 5. How to Read
        for pat in HOW_TO_READ_PATTERNS:
            if re.search(pat, clean):
                return ChatIntent.HOW_TO_READ

        # 6. Compare Terms
        if term_count >= 2:
            return ChatIntent.COMPARE_TERMS
        for pat in COMPARE_PATTERNS:
            if re.search(pat, clean) and (has_terms or "between" in clean or "vs" in clean):
                return ChatIntent.COMPARE_TERMS

        # 7. Term with Stock
        if has_stock and has_terms:
            return ChatIntent.TERM_WITH_STOCK

        # 8. Standard Term Explain
        if has_terms:
            return ChatIntent.TERM_EXPLAIN

        # 9. Stock query without resolved term
        if has_stock:
            return ChatIntent.TERM_WITH_STOCK

        # 10. Fallback to General Concept or Unclear
        if len(clean.split()) >= 3:
            return ChatIntent.GENERAL_CONCEPT

        return ChatIntent.UNCLEAR
