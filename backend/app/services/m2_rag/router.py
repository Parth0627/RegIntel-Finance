"""Deterministic and rule-based query classifier and intent router for M2.5."""

import re
from app.schemas.chat import ChatRoute
from app.services.m2_rag.company_resolver import ResolvedCompany


ADVICE_PATTERNS = [
    r"\bshould\s+i\s+(buy|sell|invest|hold)\b",
    r"\bwill\s+.*\s+(rise|fall|drop|surge|grow|increase|decrease|double|crash)\b",
    r"\bis\s+.*\s+(a\s+)?good\s+.*(buy|investment|stock|bet)\b",
    r"\b(buy|sell|hold)\s+recommendation\b",
    r"\bprice\s+target\b",
    r"\btarget\s+price\b",
    r"\bfuture\s+(price|forecast|prediction)\b",
    r"\bcan\s+i\s+expect\s+.*\s+returns\b",
    r"\bwhere\s+will\s+.*\s+go\b",
    r"\btell\s+me\s+to\s+(buy|sell|invest)\b",
    r"\b(buy|sell)\s+.*\s+(stock|shares|now|immediately)\b",
]

RELATION_PATTERNS = [
    r"\bsubsidiary\b",
    r"\bsubsidiaries\b",
    r"\bpromoter\b",
    r"\bpromoters\b",
    r"\bdirector\b",
    r"\bdirectors\b",
    r"\bparent\s+company\b",
    r"\bholding\s+company\b",
    r"\brelated\s+part(y|ies)\b",
    r"\baffiliate\b",
    r"\bassociate\s+compan(y|ies)\b",
    r"\bwho\s+owns\b",
    r"\bwho\s+controls\b",
    r"\bwho\s+are\s+the\s+promoters\b",
    r"\bwho\s+is\s+the\s+promoter\b",
    r"\bgroup\s+structure\b",
]

NUMERIC_PATTERNS = [
    r"\brevenue\b",
    r"\bturnover\b",
    r"\bprofit\b",
    r"\bpat\b",
    r"\bpbt\b",
    r"\bebitda\b",
    r"\bmargin\b",
    r"\bdebt\b",
    r"\bb쁩\b",
    r"\bnet\s+worth\b",
    r"\bcash\s+flow\b",
    r"\bhow\s+much\s+(was|is)\s+the\b",
    r"\bwhat\s+(was|is)\s+the\s+(revenue|profit|pat|debt|ebitda)\b",
    r"\bfinancials?\b",
    r"\bbalance\s+sheet\b",
]


def classify_route(question: str, companies: list[ResolvedCompany]) -> ChatRoute:
    """Classify the incoming query into one of the designated routes."""
    q_clean = question.strip().lower()

    # 1. Advice & Prediction Check (Always checks first - highest priority compliance guard)
    for pat in ADVICE_PATTERNS:
        if re.search(pat, q_clean, re.IGNORECASE):
            return ChatRoute.ADVICE_OR_PREDICTION

    # 2. Check Coverage
    # If companies were recognized, but NONE have filing evidence:
    if companies and all(not c.has_filing_evidence for c in companies):
        return ChatRoute.NOT_COVERED

    # 3. Check Relational queries (Neo4j / Graph traversal)
    for pat in RELATION_PATTERNS:
        if re.search(pat, q_clean, re.IGNORECASE):
            return ChatRoute.RELATION

    # 4. Check Numeric queries (Filing verified facts / metrics engine)
    for pat in NUMERIC_PATTERNS:
        if re.search(pat, q_clean, re.IGNORECASE):
            return ChatRoute.NUMERIC

    # 5. Check nonsensical or unanswerable queries
    corporate_keywords = re.search(
        r"\b(company|companies|filing|drhp|rhp|ipo|revenue|profit|pat|subsidiary|promoter|shares|business|director|debt|financial|turnover)\b",
        q_clean,
    )
    if not companies and not corporate_keywords:
        return ChatRoute.UNANSWERABLE

    if len(q_clean.split()) < 2:
        return ChatRoute.UNANSWERABLE

    # 6. Default to Narrative (Hybrid retrieval RAG)
    return ChatRoute.NARRATIVE
