# RegIntel Finance: Module 3 Frozen Contract (Financial Terms Chatbot & Curated Knowledge Base)

**Status**: M3.10 Final Acceptance Approved & Frozen  
**Corpus / Protocol Version**: `v1.0-frozen`  
**Direction**: Interactive conversational financial term tutor, deterministic example engine, and statutory reference explorer.  
**Strict Invariant**: No fine-tuning, no exam framing, no quizzes, no flashcards, no buy/sell advice, no price forecasts. Pure RAG retrieval with deterministic post-checks, SEBI regulatory safe redirects, and audited filing provenance.

---

## 1. Frozen API Endpoints

### 1.1 Curated Glossary Search & Lookup
- **`GET /v1/terms`**:
  - Query parameters: `query` (optional string), `category` (optional enum), `difficulty` (optional enum), `limit` (int, default `50`).
  - Response: `ResponseEnvelope[list[GlossarySearchResult]]`.
  - Invariant: Only `APPROVED` terms are served to public/customer callers.
- **`GET /v1/terms/{term_id}`**:
  - Full term detail including `plain_meaning`, `why_it_matters`, `how_to_read`, `limitations`, `simple_analogy`, `common_misconceptions`, `related_term_ids`, `history_note`, and authoritative `source_refs`. Returns `404` for unapproved draft terms.
- **`POST /v1/terms/example`**:
  - Request: `{ "term_id": "pat-margin", "instrument_id": "WAAREE", "level": "intermediate" }`
  - Response: `ResponseEnvelope[ExampleCard]`
  - Invariant: 100% deterministic Decimal arithmetic, no floats in money paths, zero LLM hallucination. Provenance hierarchy: `FILING_VERIFIED` > `PROVIDER_REPORTED` > `SYNTHETIC`.
- **`GET /v1/terms/{term_id}/example-options`**:
  - Returns up to 3 real company options with complete data (preferring M1 verified) + 1 synthetic baseline option.
- **`GET /v1/glossary`** & **`GET /v1/glossary/{term_id}`**:
  - Preserved for backward compatibility.

### 1.2 Conversational Assistant API (M3.8 / M3.9)
- **Access (AUTH-5):** every chat route needs a signed-in account. Sessions and messages carry `owner_user_id` from the verified token (never from the request body); every query filters on it inside the query, and another account's session or message answers 404. Glossary search, term detail and examples stay public.
- **`POST /v1/terms/chat`**:
  - Request: `ChatRequest(message: str, session_id: Optional[str], level: str, context: Optional[PageContext])`. A `session_id` owned by someone else starts a new conversation.
    - Invariant: Message string max length 1000 characters.
  - Response: `ChatResponse`
    - Schema: `session_id`, `message_id`, `mode` (`GROUNDED` | `GENERAL` | `REDIRECT`), `intent` (enum of 10 intents), `blocks: list[ChatBlock]`, `plain_text`, `example_card: Optional[ExampleCard]`, `example_options: list[ExampleOption]`, `follow_ups: list[str]`, `language`, `source_path` (`groq` | `gemini` | `template` | `redirect`), `model_id`, `pii_masked: bool`, `warnings: list[str]`.
  - Invariants:
    - Zero advice or prediction execution: 100% routed to safe educational redirect.
    - Automatic PII pre-masking (email, phone, PAN, Aadhaar) before any LLM invocation.
    - Deterministic template fallback when external LLM unavailable or output fails validation checks.
- **`GET /v1/terms/chat/sessions`**:
  - Lists the signed-in account's sessions (no user id is sent; it comes from the token).
- **`GET /v1/terms/chat/sessions/{session_id}`**:
  - Returns full session history with structured blocks. Scoped strictly to owner.
- **`PATCH /v1/terms/chat/sessions/{session_id}`**:
  - Renames session title. Scoped strictly to owner.
- **`DELETE /v1/terms/chat/sessions/{session_id}`**:
  - Permanently purges session and all child messages. Scoped strictly to owner.
- **`DELETE /v1/terms/chat/sessions`**:
  - Purges all sessions and messages belonging to the calling user.
- **`POST /v1/terms/chat/messages/{message_id}/feedback`**:
  - Records user rating (`helpful: bool`, `comment: Optional[str]`).

### 1.3 Administrative Review & Audit API
- **`GET /v1/admin/glossary/terms`**: Lists terms across `DRAFT` and `APPROVED` statuses with filter support (`status_filter`, `category`, `search`).
- **`POST /v1/admin/glossary/terms/{id}/approve`**: Sets status to `APPROVED`, records reviewer ID and ISO timestamp in `audit_log`.
- **`POST /v1/admin/glossary/terms/{id}/reject`**: Reverts status to `DRAFT`, records reviewer ID and ISO timestamp in `audit_log`.
- **`GET /v1/admin/terms/unknown`**: Returns triaged unknown terms queue with search counts, timestamps, and status filter (`PENDING`, `DRAFTED`, `IGNORED`).
- **`POST /v1/admin/terms/unknown/{id}/action`**: Updates unknown term status (`DRAFTED`, `IGNORED`).
- **`GET /v1/admin/terms/feedback`**: Returns aggregated learner feedback list with ratings and comments.
- **`GET /v1/admin/terms/usage`**: Returns system-wide telemetry, LLM source distribution (`groq`, `gemini`, `template`), cache entries, hit rates, and configured daily caps.

---

## 2. Intent Routing & Safety Guardrails

### 2.1 Supported Chat Intents (10 Canonical Intents)
1. `TERM_EXPLAIN`: Plain-meaning and educational explanation of a financial metric or regulatory concept.
2. `TERM_WITH_STOCK`: Worked example calculating the metric on a specific corporate entity.
3. `COMPARE_TERMS`: Side-by-side conceptual contrast of two related terms (e.g. PAT vs EBITDA).
4. `HOW_TO_READ`: Neutral interpretation guidelines across market cycles.
5. `GENERAL_CONCEPT`: Financial inquiry not yet in curated glossary (enforces no-company-digits rule).
6. `ADVICE_REQUEST`: Intercepted deterministically. Returns safe SEBI disclaimer redirect.
7. `PREDICTION_REQUEST`: Intercepted deterministically. Returns safe SEBI disclaimer redirect.
8. `OFF_TOPIC`: Politely bounds assistant to capital markets and corporate filings.
9. `SMALL_TALK`: Calm, professional greeting and tutor capability orientation.
10. `UNCLEAR`: Friendly clarification prompt with suggested starter chips.

### 2.2 Prohibited Evaluative Vocabulary (Banned Phrases)
Enforced in `config/banned_phrases.yaml` and verified by `chat_validator.py`:
- Buy / Sell directives: `buy`, `sell`, `hold`, `strong buy`, `strong sell`, `top pick`, `kharido`, `becho`, `kharid lo`.
- Valuation judgements: `undervalued`, `overvalued`, `fairly valued`, `cheap`, `expensive`.
- Performance forecasts: `price target`, `target price`, `multibagger`, `guaranteed return`, `safe return`, `risk-free`.
- Prescriptive modals: `must buy`, `should invest`, `recommendation`, `verdict`, `overall rating`.

### 2.3 General Mode Constraints
When a user asks a general question where no approved glossary entry exists:
- Strict company number isolation: No company-specific digits, percentages, or dates may be stated.
- Query logged to `unknown_term` queue for administrative review and authoring.

---

## 3. Example Engine Quality Rules (M3.7 / M3.10 Invariants)

1. **Negative Earnings Invariant**:
   - For P/E ratio and earnings-dependent multiples, if net profit or EPS is negative, the engine sets `is_meaningful = False`, `result_value = None`, and `not_meaningful_reason = "P/E ratio is not meaningful when net profit or earnings per share is negative."`
2. **Banking and Financial Sector Invariant**:
   - For banks and NBFCs, `debt-to-equity`, `ebitda`, `ebitda-margin`, `current-ratio`, `quick-ratio`, and `working-capital` are flagged with `is_comparable = False`, `is_meaningful = False`, and `not_comparable_reason = "... not standard or meaningful for banking and NBFC institutions."`
3. **Missing Data Invariant**:
   - When inputs or prior trend periods are unavailable, values are returned as `None` (never substituted with zero or synthetic numbers) with an explicit human-readable note in `unavailable_reason` or `missing_inputs_note`.
4. **Provenance Hierarchy**:
   - `FILING_VERIFIED`: Both inputs traceable to primary filing evidence IDs (e.g. Waaree DRHP).
   - `PROVIDER_REPORTED`: Input sourced from external market data provider (e.g. TCS feed).
   - `DERIVED`: Computed combination of verified filing and market inputs.
   - `SYNTHETIC`: Pedagogical round-number model explicitly marked "not company data".
5. **Pure Decimal Arithmetic**:
   - Zero `float` conversions in monetary calculation paths.

---

## 4. Rate Caps & Operational Telemetry

- **`GROQ_DAILY_REQUEST_CAP`**: 500 requests / day (Free tier protection).
- **`GROQ_DAILY_TOKEN_CAP`**: 250,000 tokens / day.
- **`CHAT_PER_USER_PER_HOUR`**: 60 requests / user / hour, stored in the database (`rate_limits`). Also counted: all AI features per user (`RATE_AI_PER_USER_PER_HOUR`) and per IP, and `AI_GLOBAL_PER_HOUR` for all users together. Over a limit: 429 with `Retry-After` and a plain message.
- **`LLM_PRIMARY`**: `groq` (llama-3.3-70b-versatile or configured model).
- **`LLM_FALLBACK`**: `gemini` (gemini-2.5-flash or configured model).
- **`LAST_RESORT`**: Deterministic template engine (100% offline, zero network, zero token consumption).

---

## 5. Database Schema (Alembic 0015, 0016, 0017)

### Tables
1. **`glossary_term`**:
   - Authoritative financial term repository with canonical term, aliases, category, difficulty, definition, plain meaning, why it matters, how to read, simple analogy, misconceptions, limitations, related terms, history note, metric link, source refs, status (`DRAFT`, `APPROVED`), reviewed_by, audit_log.
2. **`chat_session`**:
   - User conversation thread with `id`, `user_id`, `title`, `created_at`, `updated_at`.
3. **`chat_message`**:
   - Individual exchange with `id`, `session_id`, `role`, `content_json` (structured blocks), `mode`, `model_id`, `source_path`, `created_at`.
4. **`unknown_term`**:
   - Unrecognized user query triage table with `id`, `term_text`, `count`, `status` (`PENDING`, `DRAFTED`, `IGNORED`), `first_seen_at`, `last_seen_at`.

### Deprecated & Dropped Tables (M3.6)
- `quiz_question_record`, `learner_quiz_history`, `learner_module_progress`, `learner_study_event`, `learner_session`.
