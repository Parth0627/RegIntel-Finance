# RegIntel Finance: Architectural & Design Decisions

## Decision Entry Template
```markdown
### DEC-XXX: <Title>
- **Date**: YYYY-MM-DD
- **Decision**: <What was chosen>
- **Reason**: <Why it was chosen, alternatives considered, tradeoffs>
```

---

### DEC-001: Technology Stack Lock
- **Date**: 2026-10-26
- **Decision**: Stack follows software-requirements slides (authoritative): Python 3.11+ / FastAPI / SQLAlchemy 2.x / Alembic / PostgreSQL + pgvector + BM25 / Celery + Redis / Neo4j / React + TypeScript + Vite + Tailwind CSS (token-constrained) + Radix UI / ECharts / Cytoscape.js / PDF.js.
- **Rationale**: Strict alignment with Part A5 of the build guide.

---

### DEC-002: AsyncEngine Mocking in Unit Tests
- **Date**: 2026-10-26
- **Decision**: Mock `async_engine` at the module namespace in `app.api.v1.health` during isolated unit tests rather than modifying attributes on the engine instance directly.
- **Rationale**: SQLAlchemy's `AsyncEngine` attributes like `connect` are read-only descriptors in compiled extension modules; replacing the engine reference allows clean, deterministic mocking without monkeypatching internal descriptors.

---

### DEC-003: Content-Addressed PDF Storage and Bidirectional Supersedes Traversal
- **Date**: 2026-10-26
- **Decision**: PDF storage uses content addressing (`{sha256[:2]}/{sha256[2:4]}/{sha256}.pdf`) with atomic temporary writes and path traversal guards. Supersedes relationships are stored as self-referential foreign keys (`supersedes_version_id`) on `document_version`, traversed bidirectionally (backward to root, forward to latest descendant) to build chronological version chains.
- **Rationale**: Satisfies the immutability invariant, guarantees idempotent re-uploading without disk proliferation, and supports addenda/corrigenda tracking.

---

### DEC-004: Table Splitting Strategy with Repeated Headers and Hierarchical Parts
- **Date**: 2026-10-26
- **Decision**: Tables exceeding configurable row limits (default 25 data rows) are split into child table records linked via `parent_table_id`. Each child part has its own `table_id`, `part_index >= 1`, and repeats the table's `header_rows` at row indices `0` through `header_rows - 1` with `is_header=True`. The parent record represents the complete/root table (`part_index=0`, `parent_table_id=None`).
- **Rationale**: Financial tables in Indian regulatory filings (such as shareholding patterns, capitalization tables, or revenue breakdowns) often span multiple pages or 50+ rows. Repeating headers in each split part ensures every table chunk and cell extracted downstream in M1.3 and M1.4 is completely self-describing with clear column semantics, avoiding context loss during retrieval or evidence referencing.

---

### DEC-005: Structure-Aware Chunking Rules and Reciprocal Rank Fusion (RRF)
- **Date**: 2026-10-26
- **Decision**:
  1. **Section Isolation**: Chunks NEVER cross section boundaries (`section_path`). When a new section is entered, the current chunk is closed immediately.
  2. **Boundary Preferences**: Text chunks target ~300–500 tokens with paragraph/block boundary snapping and a small configurable token overlap (default ~50 tokens).
  3. **Table Chunking**: Tables become standalone chunks (`chunk_type="table"` or `"table_row_group"`). The section path and caption are prepended, and header rows are repeated so that every table chunk is completely self-contained.
  4. **Provenance & Traceability**: Every chunk explicitly records `page_start`, `page_end`, and `source_block_ids` (or `source_table_id`), guaranteeing an unbroken path to source bounding box evidence.
  5. **Hybrid Search & Fusion**: Dense embeddings (`BGE-small-en-v1.5`, 384 dimensions, normalized) and full-text search (`tsvector` with BM25-style ranking) are combined using Reciprocal Rank Fusion ($RRF(d) = \sum \frac{1}{60 + \text{rank}_i(d)}$) with hard metadata filtering (by `company_id`, `filing_type`, `section_path`, and `corpus_version`).
- **Rationale**: Financial documents contain dense domain terminology (requiring lexical exact matching) alongside descriptive concepts (requiring dense semantic matching). Structure-aware chunking prevents semantic dilution across unrelated filing sections, while RRF balances keyword precision and semantic recall without requiring manual score calibration.

---

### DEC-006: Gemini REST Transport and Pure-Python Entity Pattern Fallback
- **Date**: 2026-10-26
- **Decision**:
  1. **Gemini LLM Client Transport**: Implement the Gemini LLM client using direct HTTPS REST calls via `httpx` (targeting `https://generativelanguage.googleapis.com/v1beta/models/{model_id}:generateContent`) with Pydantic JSON schema constraints. This bypasses the C-extension dependency in `google-generativeai` (`cygrpc.pyd`), which is blocked by the host OS Application Control policy, while ensuring high performance, connection pooling, and native schema-constrained JSON extraction.
  2. **Rule Layer Architecture**: Implement `EntityRulerService` with the exact spaCy `EntityRuler` pattern schema (`[{"label": ..., "pattern": ...}]`). If `spacy` is available and permitted by the host OS, it leverages spaCy's native `EntityRuler`; otherwise, it executes via a deterministic, compiled pure-Python pattern engine that identically matches Indian corporate names, CIN, ISIN, percentages, crore/lakh/million amounts, and fiscal periods with exact character offsets mapped back to blocks, chunks, and pages.
- **Rationale**: Maintains strict functional compliance with the M1.4 specification while ensuring zero operational breakage on Windows workstations enforcing Application Control / AppLocker policies on compiled `.pyd` binaries.



---

### DEC-015: M2 Market-Lane Rules and Revised Architecture
- **Date**: 2026-11-04
- **Decision**:
  1. **Provenance on Every Value**: Every number returned by an API or shown in the UI carries: `value` (Decimal), `unit`, `period`, `basis`, `as_of`, `source_name`, `provenance_class` (`FILING_VERIFIED`, `PROVIDER_REPORTED`, `DERIVED`, `CSV_IMPORTED`), and `quality_flags[]`. `DERIVED` values list `input_value_ids` and inherit the weakest input class. Only `FILING_VERIFIED` values may display a "Verified from filing" badge or evidence chip.
  2. **No Recommendations, Ever**: Zero buy/sell/hold, price targets, forecasts, "undervalued/overvalued", "good/bad investment", "best stock", composite scores, or overall ranks. Parameter-wise statements only, tied to named metrics. No API schema field may be named `score`, `rank`, `rating`, `verdict`, or `recommendation` (enforced via schema tests).
  3. **LLM as Writer, Not Source**: The model receives only a compact fact pack built from the internal database ($\le 3,000$ tokens). It may never add facts from its internal pre-training knowledge. Every number and comparison in output must be traceable to the fact pack; outputs failing deterministic validation are rejected and replaced by a fallback template.
  4. **Market Data Hygiene**: Zero silent forward-filling or estimation. Missing values remain missing with an explicit reason. Decimal arithmetic used for all financial amounts and ratios.
  5. **Provider Safety & Anti-Scraping**: API keys in `.env` only. Rate limiters and circuit breakers enforce provider limits. No scraping of prohibited websites (`nseindia.com`, `niftyindices.com`). Unofficial sources (`yfinance`) are cached fallbacks only.
  6. **Legal Disclaimer**: Server-side fixed disclaimer (`"Educational information, not investment advice. Not a SEBI-registered adviser or research analyst. Data may be delayed or incomplete."`) present on every view and never generated by the LLM.
  7. **Offline CI Testing**: CI test suites use recorded fixtures for every external provider and LLM. Live API calls restricted to manual smoke tests.
- **Rationale**: Aligns project expansion into broad market comparison with strict SEBI educational compliance, user trust honesty, and technical reliability.

---

### DEC-016: Historical Replay Price Series Adjustment and Simulation Clock (M4.7)
- **Date**: 2026-11-24
- **Decision**:
  1. **Consistent Split and Dividend Adjustment**: Stored daily price bars (`PriceBar`) are sourced via `yfinance` with `auto_adjust=True`, meaning Open, High, Low, and Close are backward-adjusted for both stock splits/bonus issues and cash dividends (total return equivalent series).
  2. **Single Series Invariant**: Order execution, mark-to-market valuation, cash balance, and performance analytics use this exact identical series. Because prices are total return adjusted, cash dividends are not credited separately into cash balances (avoiding double-counting dividend returns).
  3. **User-Facing Disclosure**: The simulation UI, order preview, and analytics display clear disclosures: *"Prices are backward-adjusted for splits, bonuses, and cash dividends, so they may differ from historical unadjusted spot quotations on that day. Dividends are reflected in total return price series rather than cash credits."*
  4. **Simulation Clock Authority**: `get_view_date(portfolio)` in `simulation_clock.py` is the single source of truth for portfolio time horizons. In `LIVE_PRACTICE` mode it returns the latest available session data date; in `REPLAY` mode it strictly returns `portfolio.sim_date`. All readers (quote service, price history, metrics engine, benchmark series, behaviour analytics, and AI packs) must filter `trade_date <= sim_date` to prevent look-ahead bias.
  5. **Non-PIT Data Masking**: Free and market provider fundamentals, current shareholding, current size buckets, and index membership are not point-in-time and are masked in replay mode with honest explanations.
- **Rationale**: Guarantees mathematical continuity of portfolio equity curves without introducing artificial corporate action cash balance shocks, prevents future data leakage during historical simulations, and adheres strictly to truth-in-data principles.
