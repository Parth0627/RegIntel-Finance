# RegIntel Finance: Module 2 Contract (Frozen Specification)

## 1. Overview & Provenance Model
Module 2 provides institutional market comparison across the Indian equity universe (Nifty 500, Nifty Smallcap 250, Nifty Microcap 250), with strict non-advisory parameter comparisons and source-grounded LLM summaries.

### 1.1 Provenance Hierarchy (Weakest Wins)
Every number returned carries a `ProvenanceClass`:
1. `FILING_VERIFIED`: Extracted deterministically from reviewed SEBI offer documents (M1 pipeline). Eligible for exact PDF page and bounding-box evidence chips.
2. `CSV_IMPORTED`: Ingested from verified official exchange constituent lists or shareholding disclosures.
3. `PROVIDER_REPORTED`: Fetched via broker APIs (Angel One) or cached market data (`yfinance`).
4. `DERIVED`: Computed mathematically from multiple inputs. Automatically inherits the weakest input class.

---

## 2. API Endpoints

### 2.0 Access (AUTH-2 to AUTH-5)

- Compare tables, prices, shareholding and instrument metadata are public.
- `POST /v1/compare/summary`, `GET /v1/instruments/{id}/summary` and `POST /v1/chat/query`
  need a signed-in account (JWT access token). They are limited per user per hour
  (summaries: `SUMMARY_PER_USER_PER_HOUR`; filing Q&A: `CHAT_PER_USER_PER_HOUR`), across all AI
  features per user and per IP, and for all users together (`AI_GLOBAL_PER_HOUR`). Over a
  limit: 429 with `Retry-After` and a message such as "You've used your 30 AI summaries this
  hour. Try again in 12 minutes." These routes store no per-user data.

### 2.1 Scorecard Comparison
- **`POST /v1/compare`**
  - **Request**:
    ```json
    {
      "instrument_ids": ["inst_1", "inst_2"],
      "tier": "BEGINNER",
      "metric_ids": null,
      "as_of": null
    }
    ```
  - **Response**: `ResponseEnvelope[CompareResponseData]`
    - `instruments`: `ComparedInstrumentHeader[]`
    - `metric_rows`: `ComparisonMetricRow[]` (with ValueObject per instrument and directional `leader`)
    - `warnings`: `ComparabilityWarning[]` (`DIFFERENT_SECTOR`, `FINANCIAL_SECTOR_MIX`, `MIXED_PROVENANCE`, etc.)
    - `legal_disclaimer`: Constant non-advice notice.

### 2.2 Rebased Historical Price Series
- **`GET /v1/compare/prices?instrument_ids=inst_1&instrument_ids=inst_2`**
  - **Response**: `ResponseEnvelope[ComparePricesResponseData]`
    - Returns date-aligned historical adjusted closes rebased to 100.0 at the earliest common trading date.

### 2.3 Shareholding Pattern
- **`GET /v1/compare/shareholding?instrument_ids=inst_1&instrument_ids=inst_2`**
  - **Response**: `ResponseEnvelope[CompareShareholdingResponseData]`
    - Standardized breakdown of Promoter, FII, DII, Public, Pledged holdings, and shareholder counts.

### 2.4 AI-Generated Grounded Summary
- **`POST /v1/compare/summary`**
  - **Request**:
    ```json
    {
      "instrument_ids": ["inst_1", "inst_2"],
      "tier": "BEGINNER"
    }
    ```
  - **Response**: `ResponseEnvelope[SummaryResponseData]`
    - `summary`: `LlmSummaryPayload` (`sections[]`, `beginner_summary[]`, `expert_summary[]`, `data_gaps[]`)
    - `fact_pack_hash`: SHA-256 hash of the sanitized input Fact Pack.
    - `generated_by`: `"groq"` | `"gemini"` | `"deterministic_template"`
    - `source_path`: `"groq"` | `"gemini"` | `"template"`
    - `model_id`: Active model identifier.
    - `cached`: Boolean indicating in-memory cache hit.
    - `disclaimer`: Fixed statutory educational disclaimer.
    - `ai_notice`: System-attached transparency notice.
    - `check_results`: Deterministic post-check validation audit.

### 2.5 Single Instrument Metadata & Summary
- **`GET /v1/instruments?query=&sector=&size_bucket=&limit=50`**
- **`GET /v1/instruments/{id}`**
- **`GET /v1/instruments/{id}/summary?tier=BEGINNER`**

### 2.6 Filing Q&A (Graph-Augmented RAG)
- **`POST /v1/chat/query`**
  - **Request**:
    ```json
    {
      "company_ids": ["WAAREEENER"],
      "question": "Who are the subsidiaries of Waaree Energies?",
      "filters": {"period": "FY2024", "basis": "consolidated", "doc_type": "DRHP"},
      "ablation_mode": "B3"
    }
    ```
  - **Response**: `ResponseEnvelope[ChatQueryResponseData]`
    - `route`: `RELATION` | `NUMERIC` | `NARRATIVE` | `ADVICE_OR_PREDICTION` | `NOT_COVERED` | `UNANSWERABLE`
    - `answer`: Grounded educational text with structured citations.
    - `citations`: `ChatCitation[]` (evidence_id, page_number, quote, section_title, url).
    - `related_entities`: `RelatedEntity[]` (subsidiaries, promoters from Knowledge Graph).
    - `suggested_followups`: `string[]`
    - `warnings`: Warning objects (e.g. `OUT_OF_COVERAGE`, `ABSTAINED_UNCERTAIN`).
    - `trace`: `TraceInfo` (route, model_id, prompt_version, tokens, latency_ms, ablation_mode).

---

## 4. Beginner Experience Specification (M2.4e & M2.6b)

### 4.1 Dual Presentation Modes (Simple vs. Detailed)
- **Simple Mode**:
  - Word count: 60–120 words maximum.
  - Plain conversational tone naming companies explicitly in leader sentences.
  - Relative comparisons using everyday phrasing (e.g. "about ₹12 more per share", "nearly double the operating margin").
  - **Zero Banned Statistics Jargon**: Absolutely prohibits `standard deviation`, `variance`, `correlation coefficient`, `r-squared`, `p-value`, `z-score`, `sharpe ratio`, `treynor`, `alpha`, `beta`, `hhi`, and `herfindahl`.
  - Median statistics are strictly suppressed when comparing fewer than 5 securities.
- **Detailed Mode**:
  - Full institutional scorecard breakdown with structured bulleted evidence.
  - Zero bullet duplication across sections.

### 4.2 "At a Glance" Visual Comparison Cards (M2.6b)
- Three foundational parameter dimensions:
  1. **Valuation & Price**: P/E, P/B, Market Capitalization.
  2. **Profitability & Margins**: Operating Margin, Return on Equity (ROE).
  3. **Financial Health & Obligations**: Debt-to-Equity, Interest Coverage.
- **Banking / NBFC Exclusion**: Debt-to-Equity is marked "Not applicable for banks/lenders" to reflect standard credit institution accounting practices.
- **Plausibility Guards**: P/E on negative earnings is displayed as `"Not meaningful (Loss-making)"` instead of negative multiples.
- Direct educational entry points to curated financial glossary popovers.
