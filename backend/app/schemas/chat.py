"""RegIntel Finance - Module 3.8 Chatbot Schemas.

Pydantic schemas for:
- Chat request payloads and context binding
- Block-based response formatting (text, example, related)
- Intent routing results
- Session and message envelopes
- Unknown-terms triage models
"""

from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import Any
from pydantic import BaseModel, Field

from app.schemas.terms import ExampleCard, ExampleOption


# --- Module 2.5 Filing Q&A (Graph-Augmented RAG) Schemas ---


class AblationMode(str, Enum):
    """Ablation benchmark study configurations."""

    B0 = "B0"
    B1 = "B1"
    B2 = "B2"
    B3 = "B3"
    FULL = "B3"
    NO_GRAPH = "B2"
    NO_HYBRID = "B1"
    NO_RERANK = "B0"
    BM25_ONLY = "BM25_ONLY"
    DENSE_ONLY = "DENSE_ONLY"


class ChatRoute(str, Enum):
    """Categorized intent route for filing queries."""

    ADVICE_OR_PREDICTION = "ADVICE_OR_PREDICTION"
    NOT_COVERED = "NOT_COVERED"
    RELATION = "RELATION"
    NUMERIC = "NUMERIC"
    NARRATIVE = "NARRATIVE"
    UNANSWERABLE = "UNANSWERABLE"


class ChatCitation(BaseModel):
    """Evidence citation linking an answer claim to primary filing excerpts."""

    evidence_id: str | None = None
    doc_id: str | None = None
    page_number: int | None = None
    quote: str | None = None
    source_type: str | None = None
    table_name: str | None = None
    chunk_id: str | None = None


class RelatedEntity(BaseModel):
    """Entity discovered via knowledge graph relational facts."""

    entity_id: str | None = None
    canonical_name: str | None = None
    relation_type: str | None = None
    description: str | None = None


class TraceInfo(BaseModel):
    """Diagnostic trace metadata for auditability and ablation studies."""

    route: str | None = None
    model_id: str | None = None
    latency_ms: float | None = None
    ablation_mode: str | None = None
    tokens_used: int | None = None


class QueryFilters(BaseModel):
    """Explicit or extracted search constraints."""

    period: str | None = None
    basis: str | None = None
    doc_type: str | None = None


class ChatQueryRequest(BaseModel):
    """User query payload for POST /v1/chat/query."""

    question: str = Field(..., min_length=1, max_length=1000)
    company_ids: list[str] | None = None
    filters: QueryFilters | None = None
    ablation_mode: AblationMode = AblationMode.B3


class ChatQueryResponseData(BaseModel):
    """Response payload for corporate filing Q&A."""

    route: ChatRoute
    answer: str
    citations: list[ChatCitation] = Field(default_factory=list)
    suggested_followups: list[str] = Field(default_factory=list)
    warnings: list[dict[str, Any]] = Field(default_factory=list)
    trace: TraceInfo | None = None
    related_entities: list[RelatedEntity] = Field(default_factory=list)


# --- Module 3.8 Financial Terms Chatbot Schemas ---


class ChatIntent(str, Enum):
    """Enumeration of validated user intents."""

    TERM_EXPLAIN = "TERM_EXPLAIN"
    TERM_WITH_STOCK = "TERM_WITH_STOCK"
    COMPARE_TERMS = "COMPARE_TERMS"
    HOW_TO_READ = "HOW_TO_READ"
    GENERAL_CONCEPT = "GENERAL_CONCEPT"
    ADVICE_REQUEST = "ADVICE_REQUEST"
    PREDICTION_REQUEST = "PREDICTION_REQUEST"
    OFF_TOPIC = "OFF_TOPIC"
    SMALL_TALK = "SMALL_TALK"
    UNCLEAR = "UNCLEAR"


class ChatMode(str, Enum):
    """Mode of generation."""

    GROUNDED = "GROUNDED"
    GENERAL = "GENERAL"
    REDIRECT = "REDIRECT"
    CLARIFICATION = "CLARIFICATION"


class PageContext(BaseModel):
    """Context passed from frontend application page where user opened chat."""

    term_id: str | None = Field(None, description="Term clicked or opened from Glossary or Scorecard")
    instrument_id: str | None = Field(None, description="Stock or security currently viewed")
    source_page: str | None = Field(None, description="'terms', 'stock', 'compare', 'portfolio'")
    displayed_value: Decimal | None = Field(None, description="Current metric value displayed on screen")


class ChatRequest(BaseModel):
    """User prompt payload for POST /v1/terms/chat."""

    session_id: str | None = Field(None, description="Existing session UUID, or None to create a new session")
    message: str = Field(..., min_length=1, max_length=1000, description="User question or statement")
    level: str = Field("intermediate", description="'beginner', 'intermediate', 'advanced'")
    context: PageContext | None = Field(None, description="Optional page context")
    user_id: str | None = Field("anonymous_learner", description="User identifier for rate-limiting and ownership")
    # Set by the server from the signed-in account; any client value is overwritten
    owner_user_id: str | None = Field(None, description="Signed-in owner (set by the server)")


class ChatBlock(BaseModel):
    """Structured response segment with explicit provenance grounding."""

    type: str = Field(..., description="'text', 'example', 'related'")
    text: str = Field(..., description="Educational prose or explanation")
    value_ids: list[str] = Field(default_factory=list, description="IDs of cited values (v1, v2, ...)")
    term_ids: list[str] = Field(default_factory=list, description="Referenced canonical glossary term IDs")


class ChatResponse(BaseModel):
    """Full grounded assistant response envelope."""

    session_id: str = Field(..., description="Active session UUID")
    message_id: str = Field(..., description="Created message UUID")
    mode: ChatMode = Field(..., description="GROUNDED, GENERAL, REDIRECT, or CLARIFICATION")
    intent: ChatIntent = Field(..., description="Detected intent")
    blocks: list[ChatBlock] = Field(default_factory=list, description="Structured pedagogical blocks")
    plain_text: str = Field(..., description="Full consolidated readable response")
    follow_ups: list[str] = Field(default_factory=list, description="Suggested follow-up questions")
    language: str = Field("en", description="'en', 'hi', or 'hinglish'")
    source_path: str = Field(..., description="'groq', 'gemini', 'template', or 'redirect'")
    model_id: str = Field(..., description="Model identifier used, or 'deterministic_engine'")
    example_card: ExampleCard | None = Field(None, description="Full deterministic ExampleCard if stock resolved")
    example_options: list[ExampleOption] = Field(default_factory=list, description="Alternative stocks available")
    pii_masked: bool = Field(False, description="True if personal data patterns were masked before processing")
    warnings: list[str] = Field(default_factory=list, description="Safety or audit warnings")


class ChatSessionResponse(BaseModel):
    """Session summary for listing past conversations."""

    id: str
    user_id: str
    title: str
    created_at: datetime
    updated_at: datetime
    message_count: int = 0


class ChatMessageItem(BaseModel):
    """Single message item within a session."""

    id: str
    session_id: str
    role: str
    content_json: dict[str, Any]
    mode: str
    model_id: str | None = None
    source_path: str | None = None
    created_at: datetime


class ChatSessionDetail(BaseModel):
    """Detailed session view including ordered conversation messages."""

    id: str
    user_id: str
    title: str
    created_at: datetime
    updated_at: datetime
    messages: list[ChatMessageItem] = []


class UnknownTermItem(BaseModel):
    """Item in the unknown-terms administrator triage queue."""

    id: str
    term_text: str
    count: int
    status: str
    first_seen_at: datetime
    last_seen_at: datetime


class ChatSessionRenameRequest(BaseModel):
    """Payload to rename a conversation thread."""

    title: str = Field(..., min_length=1, max_length=255, description="New title for the session")


class ChatFeedbackRequest(BaseModel):
    """Learner feedback on an assistant message."""

    helpful: bool = Field(..., description="True if helpful, False if unhelpful or incorrect")
    comment: str | None = Field(None, max_length=1000, description="Optional user comment or reason")


class ChatFeedbackItem(BaseModel):
    """Admin record of learner feedback."""

    message_id: str
    session_id: str
    role: str
    mode: str
    source_path: str | None = None
    model_id: str | None = None
    plain_text: str = ""
    helpful: bool
    comment: str | None = None
    timestamp: str


class ChatUsageResponse(BaseModel):
    """Aggregated usage and capacity metrics for admin telemetry."""

    total_sessions: int
    total_messages: int
    source_distribution: dict[str, int]
    cache_entries: int
    estimated_cache_hit_rate_pct: float
    caps: dict[str, Any]

