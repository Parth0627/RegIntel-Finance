# RegIntel Finance - Module 4 Alignment Audit (M4.3a)

**Audit Date**: November 2026  
**Scope**: Codebase audit of Module 4 (Ledger Schema, Order Execution Engine, and Portfolio Analytics: M4.1–M4.3) and surrounding dependencies (Market Data M2, Auth M1, LLM Services M2.4, Glossary M3, Frontend Shells).  
**Constraint**: Audit only — zero code modifications made.

---

## 1. Price Source

- **Where M4.2 gets dated quotes from**:
  M4.2 queries the M2 relational database storage layer via `DatedQuoteService` located at `backend/app/services/m4_portfolio/quote_service.py`. It does **not** read old CSV files directly at runtime; it reads verified database records.
- **Database Tables**:
  1. `instrument` (`Instrument` model in `backend/app/models/instruments.py`): Resolves the ticker symbol to an `instrument_id`.
  2. `price_bar` (`PriceBar` model in `backend/app/models/market.py`): Primary source. Looks up historical daily OHLCV closing price (`PriceBar.close`) on or before the execution date (`trade_date <= target_date`), ordered descending by `trade_date` with `limit(1)`.
  3. `quote_snapshot` (`QuoteSnapshot` model in `backend/app/models/market.py`): Secondary fallback if no `price_bar` exists, comparing snapshot timestamp (`as_of.date()`) against target date.
- **Core Functions**:
  - `DatedQuoteService.get_dated_quote(session: Session, symbol: str, as_of_date_str: str, staleness_threshold_days: int = 5) -> DatedQuoteResult`
  - Returns `DatedQuoteResult` dataclass with `price: Decimal | None`, `quote_id: str | None`, `quote_date: str | None`, `is_stale: bool`, `error_reason: str | None`, and `warnings: list[str]`.
- **Handling of Stale and Missing Quotes**:
  - **Exact Match** ($\Delta t = 0$ days): Valid, executed at closing price, `is_stale=False`, no warnings.
  - **Permissible Staleness** ($1 \le \Delta t \le 5$ calendar days): Accommodates weekends and market holidays. Valid, executed at latest available close, `is_stale=True`, surfaces typed warning:  
    `"STALE_QUOTE: Executed using latest available closing quote from {trade_dt} ({days_diff} calendar days prior to {as_of_date_str})"`.
  - **Staleness Exceeded** ($\Delta t > 5$ calendar days): Rejected without execution. Returns `price=None`, `is_valid=False`, typed error:  
    `"STALE_QUOTE_EXCEEDED: Most recent verified quote for {symbol} is from {trade_dt}, exceeding the 5-day staleness threshold (delta: {days_diff} days)"`.
  - **Missing Quote**: If symbol is not registered or no bars exist on or prior to the date, returns `price=None`, `is_valid=False`, typed error:  
    `"MISSING_QUOTE: No verified price quote available for {symbol} on or before {as_of_date_str}"`.
  - **Zero Invented Prices**: The engine strictly enforces that orders never execute at an invented or unverified price.

---

## 2. Ownership & Authentication Guards

- **Ownership Model**:
  - Portfolios belong to an **anonymous session ID** (`owner_session_id: str`), **not** to a logged-in user (`users.user_id`).
  - In `backend/app/models/portfolio.py`:
    ```python
    owner_session_id: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    ```
    There is no foreign key constraint to `users.user_id`.
- **Authentication Guards**:
  - **None exist on M4 endpoints**.
  - All endpoints in `backend/app/api/v1/portfolios.py` depend exclusively on `db: Annotated[Session, Depends(get_sync_db)]`.
  - There is no JWT verification, no `get_current_user` dependency, and no session validation. Any caller possessing a valid `portfolio_id` UUID can view details, fetch analytics, and execute simulated orders on that portfolio.

---

## 3. Existing Endpoints and Schemas

All endpoints are mounted on prefix `/v1/portfolios` in `backend/app/api/v1/portfolios.py` and wrapped in `ResponseEnvelope[T]` (`status: "ok" | "error" | "partial"`, `data: T`, `warnings: list`, `request_id: str`, `timestamp: str`):

| Method & Route | Request Schema | Response Schema | Envelope Usage | Error Codes / Status |
| :--- | :--- | :--- | :--- | :--- |
| `POST /v1/portfolios` | `CreatePortfolioRequest` (`owner_session_id?: str`, `starting_cash?: Decimal = 1000000.00`, `base_currency?: str = "INR"`) | `ResponseEnvelope[PortfolioResponse]` | Standard `ok_response` (HTTP 201) | 422 Validation Error |
| `GET /v1/portfolios/{portfolio_id}` | None | `ResponseEnvelope[PortfolioResponse]` | Standard `ok_response` (HTTP 200) | 404 Not Found (`"Portfolio '{id}' not found"`) |
| `POST /v1/portfolios/{portfolio_id}/orders` | `CreateOrderRequest` (`client_order_id: str`, `symbol: str`, `side: BUY\|SELL`, `quantity: int > 0`, `as_of_date: YYYY-MM-DD`) | `ResponseEnvelope[OrderFillResponse]` | `ok_response` with warnings list if quote stale or idempotent replay (HTTP 200) | 400 Bad Request (Insufficient cash, oversell, missing quote, stale quote exceeded); 404 Not Found (Portfolio not found); 422 Validation Error |
| `GET /v1/portfolios/{portfolio_id}/analytics` | Query: `as_of_date?: str` (YYYY-MM-DD) | `ResponseEnvelope[PortfolioAnalyticsResponse]` | `ok_response` with analytics warnings list (HTTP 200) | 400 Bad Request (Invalid date format); 404 Not Found; 422 Validation Error |
| `GET /v1/portfolios/{portfolio_id}/equity-curve` | Query: `as_of_date?: str` (YYYY-MM-DD) | `ResponseEnvelope[list[EquityCurvePoint]]` | `ok_response` with curve points list (HTTP 200) | 400 Bad Request (Invalid date format); 404 Not Found; 422 Validation Error |

---

## 4. Analytics Provided by M4.3 & Observation Rules

The `GET /v1/portfolios/{portfolio_id}/analytics` endpoint returns `PortfolioAnalyticsResponse` containing:

1. **Valuation & Balance**:
   - `starting_cash`: Initial balance ($V_0 = \text{₹10,00,000.00}$).
   - `current_cash`: Cash balance as of evaluation date reconstructed from ledger deltas.
   - `invested_value`: Aggregate mark-to-market value of all currently held whole shares $\sum_i q_{i,t} \cdot p_{i,t}$.
   - `total_equity`: Total portfolio equity $V_t = \text{current\_cash} + \text{invested\_value}$.
2. **Returns (Fixed Starting Balance, No External Cash Flows)**:
   - `total_return_amount`: $V_t - V_0$.
   - `total_return_pct`: $\left(\frac{V_t}{V_0} - 1\right) \times 100$, quantized to paisa (`Decimal("0.01")`).
3. **Risk Statistics**:
   - `max_drawdown_pct`: Peak-to-trough high-water mark drawdown: $\max_t \left(1 - \frac{V_t}{\max_{u \le t} V_u}\right) \times 100$.
   - `annualized_volatility` (`StatisticItem`): Sample standard deviation of discrete daily returns $r_t = \frac{V_t - V_{t-1}}{V_{t-1}}$, annualized via $s \times \sqrt{252} \times 100$.
     - **Minimum Observation Rule**: Requires **at least 3 daily return observations** ($M \ge 3$, which requires at least 4 dates on the curve).
     - **Unavailable Statistic Rule**: If $M < 3$, status is set to `status="UNAVAILABLE"`, `value=None`, `reason="Fewer than 3 return observations available (observed: M)"`, and `assumption="Requires >= 3 daily returns; annualized via sample std dev * sqrt(252)"`.
4. **Asset Allocation**:
   - `allocation`: List of `AllocationItem` (`CASH` and individual `EQUITY` symbols with monetary `market_value` and percentage `weight_pct`).
   - Normalization: Uses Hare-Niemeyer largest-remainder residual adjustment to ensure total weights sum strictly to $100.00\%$.
5. **Holdings Table**:
   - `holdings`: List of `HoldingAnalyticsItem` with `symbol`, `quantity`, `avg_cost` (weighted-average acquisition cost per share), `last_price` (closing quote), `total_cost`, `market_value`, `unrealized_pnl` ($market\_value - total\_cost$), `unrealized_pnl_pct`, `allocation_pct`, `quote_date`, and `is_stale`.
6. **Missing Price Policy**:
   - **No silent forward fill**. If a stock is held on an evaluation date but no price exists within the 5-calendar-day threshold, position valuation falls back to book acquisition cost and appends a typed warning to `warnings`.
7. **Equity Curve Series**:
   - `equity_curve`: Chronological list of `EquityCurvePoint` carrying `date`, `equity`, `cash`, `invested_value`, `daily_return_pct`, `peak_equity`, `drawdown_pct`, and `snapshot_version` (`v1.0-pilot`).

---

## 5. Benchmark Data (Nifty 50)

- **Do index bars for Nifty 50 exist?**:
  **NO**. There are currently no index price bars for Nifty 50 in `price_bar` or any other table.
- **Is NIFTY 50 registered as an instrument?**:
  **NO**. In `data/regintel.db`, the `instrument` table contains 70 corporate equities (e.g. `RELIANCE`, `TCS`, `INFY`, `WAAREEENER`), all with `exchange = 'NSE'`. No index ticker (`NIFTY50`, `NIFTY`, `^NSEI`) is registered in `instrument`.
- **Database Status**:
  In `data/regintel.db`, `price_bar` currently has 0 persistent rows (price bars are populated via test fixtures or provider ingestion).
- **What IS available**:
  1. `data/universe/ind_nifty500list.csv`: Nifty 500 constituents with Symbol, Company Name, Industry, and ISIN.
  2. `data/universe/ind_niftysmallcap250list.csv` & `data/universe/ind_niftymicrocap250list.csv`: Smallcap and microcap constituent lists.
  3. `index_membership` table: Maps registered instruments to index names (e.g., `'Nifty 500'`).
  4. The `PriceBar` schema fully supports OHLCV bars for any instrument ID. If benchmark comparison is required in M4.4/M4.5, a benchmark instrument (e.g. `NIFTY50`) and associated historical closing price bars can be seeded into `instrument` and `price_bar`.

---

## 6. LLM Service Availability

- **Does `backend/app/services/llm` exist?**:
  **YES**. The entire LLM infrastructure built during M2.4 is present and active:
  - `LlmClient` interface ([backend/app/services/llm/client_interface.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/services/llm/client_interface.py)).
  - `GroqClient` ([backend/app/services/llm/groq_client.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/services/llm/groq_client.py)): Primary provider using `openai/gpt-oss-120b` or configurable Groq model.
  - `GeminiClient` ([backend/app/services/llm/gemini_client.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/services/llm/gemini_client.py)): Fallback provider using Google Gemini API (`gemini-1.5-flash`).
  - `TemplateSummarizer` ([backend/app/services/llm/template_summarizer.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/services/llm/template_summarizer.py)): Offline deterministic template engine fallback requiring zero network access and zero API keys.
  - `SummaryValidator` & Banned Phrases ([backend/app/services/llm/summary_validator.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/services/llm/summary_validator.py)): Scans generated text against `config/banned_phrases.yaml` (rejecting words like *buy, sell, hold, undervalued, target price, best stock*) and reconciles numbers against the fact pack.
  - `SummaryService` Orchestrator ([backend/app/services/llm/summary_service.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/services/llm/summary_service.py)): Manages request caps (`GROQ_DAILY_REQUEST_CAP = 1000`), token caps (`GROQ_DAILY_TOKEN_CAP = 500000`), per-user hourly rate limits (`SUMMARY_PER_USER_PER_HOUR = 30`), single-flight deduplication, and SHA-256 caching (`SUMMARY_CACHE_TTL_SECONDS = 3600`).
  - `FactPackBuilder` ([backend/app/services/llm/fact_pack.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/services/llm/fact_pack.py)): Assembles compact structured fact packs with value citations.

---

## 7. Glossary Status (Module 3)

- **Does the M3 glossary exist with term IDs?**:
  **NO**.
  - `data/glossary/terms.yaml` exists but contains only an empty list `terms: []`.
  - `backend/app/api/v1/glossary.py` contains only `# Placeholder for glossary.py`.
  - `backend/app/services/m3_learning/` is an empty directory.
  - Note: In `backend/app/services/market/parameters.py`, metrics have conceptual glossary slugs (`glossary_slug: "pe-ratio"`, `"roe"`, `"debt-to-equity"`), but the glossary backend and term definitions are not yet implemented because M3 was explicitly deferred.

---

## 8. Frontend Status (M4 Screens & Shells)

- **Existing M4 Screens**:
  - `frontend/src/pages/Portfolio.tsx` exists as an empty placeholder (`// Placeholder for frontend/src/pages/Portfolio.tsx`).
  - The route `/portfolio` is **not mounted** in `frontend/src/App.tsx`.
- **Layout Shell**:
  - Customer screens use `CustomerShell` ([frontend/src/components/layout/CustomerShell.tsx](file:///c:/Users/artha/Downloads/Capstone/frontend/src/components/layout/CustomerShell.tsx)), which provides light/dark theme toggling, top navigation tabs, customer disclaimers, and tablet/desktop responsive layout.
- **Feature Flag Configuration**:
  - Feature flags are defined in `frontend/src/features.ts` (not `src/config/features.ts`).
  - The portfolio entry is already declared:
    ```typescript
    {
      id: 'portfolio',
      title: 'Practice Portfolio',
      path: '/portfolio',
      status: 'in_development',
      description: 'Simulated tracking portfolio and disclosure alerts.',
    }
    ```
    Its status is currently `'in_development'`.

---

## 9. Invariants & Test Coverage Review

| Invariant | Enforced At | Test Verification | Status |
| :--- | :--- | :--- | :---: |
| **Cash $\ge 0$** | DB CHECK `portfolio_cash_non_negative`; `OrderExecutionEngine` pre-check | `test_m4_1_ledger_schema.py::test_db_constraint_portfolio_cash_non_negative`<br>`test_m4_2_order_engine.py::test_insufficient_cash_rejection` | Fully Covered |
| **Holdings Quantity $\ge 0$ (No Short Selling)** | DB CHECK `holding_quantity_non_negative`; `OrderExecutionEngine` oversell pre-check | `test_m4_1_ledger_schema.py::test_db_constraint_holding_quantity_non_negative`<br>`test_m4_2_order_engine.py::test_oversell_short_selling_prohibited` | Fully Covered |
| **Order Quantity Integer $> 0$** | DB CHECK `order_quantity_positive`; Pydantic `gt=0` | `test_m4_1_ledger_schema.py::test_db_constraint_order_quantity_positive`<br>`test_m4_2_order_engine.py::test_zero_and_negative_quantities_rejected` | Fully Covered |
| **Append-Only Ledger (No UPDATE/DELETE)** | Database triggers `trg_no_update_ledger_entry`, `trg_no_delete_ledger_entry`; ORM event listeners | `test_m4_1_ledger_schema.py::test_append_only_ledger_rejects_update`<br>`test_m4_1_ledger_schema.py::test_append_only_ledger_rejects_delete` | Fully Covered |
| **Idempotency** | DB UNIQUE constraint `(portfolio_id, client_order_id)`; Order engine returns stored fill with `IDEMPOTENT_REPLAY` | `test_m4_1_ledger_schema.py::test_db_constraint_order_unique_client_order_id`<br>`test_m4_2_order_engine.py::test_m4_2_c_idempotency_duplicate_client_order_id` | Fully Covered |
| **Concurrency / No Double Spend** | SQL transaction with `with_for_update()` row locking on `Portfolio` | `test_m4_2_order_engine.py::test_m4_2_b_concurrency_no_cash_or_share_overdraw` (ThreadPoolExecutor with 5 concurrent threads) | Fully Covered |
| **Ledger Replay** | Reconstructing cash and holdings state solely from `ledger_entry` records up to date $t$ | `test_m4_3_analytics.py::test_m4_3_a_hand_computed_and_independent_calc` | Verified in Analytics |

*Minor Test Coverage Gap*:
- **Full Table Re-derivation Audit**: An explicit recovery test that purges the `holding` table and reconstructs the entire position table purely by executing a replay script against `ledger_entry` is not yet an automated standalone test.

---

## 10. Risks & Gaps Affecting M4.4a to M4.5 (With Recommended Adaptations)

1. **Portfolio Discovery / Session Persistence**:
   - *Risk*: Portfolios are keyed to `owner_session_id`, but there is currently no `GET /v1/portfolios` lookup endpoint by session or active user. In the UI, if a user refreshes the page or changes browser tabs, they cannot look up their existing `portfolio_id` without storing it in browser `localStorage`.
   - *Recommended Adaptation*: In M4.4a, add a simple endpoint `GET /v1/portfolios?owner_session_id=...` or `GET /v1/portfolios/active` to allow the frontend to restore or initialize the user's simulation session seamlessly.

2. **Benchmark Data (Nifty 50) Absent**:
   - *Risk*: M4.4 / M4.5 charts expect to compare portfolio equity performance against the Nifty 50 benchmark, but Nifty 50 index price bars do not exist in the database.
   - *Recommended Adaptation*: Either (a) register `NIFTY50` in `instrument` and seed historical benchmark daily closing price bars into `price_bar`, or (b) provide a deterministic benchmark generator service that yields benchmark equity curves for comparison, or (c) gracefully flag benchmark comparison as `UNAVAILABLE` if data is unseeded.

3. **M3 Glossary Unavailable for Metric Tooltips**:
   - *Risk*: If M4.4 UI metric tooltips attempt to route or link to `/terms/:slug`, the terms page is a placeholder and will not resolve.
   - *Recommended Adaptation*: Embed self-contained, plain-language metric definitions (Plain vs Expert) directly within the frontend component tooltips (mirroring the parameter dictionary in `backend/app/services/market/parameters.py`), rather than relying on external M3 glossary routes.

4. **Zero Model Training & Privacy Guardrails**:
   - *Risk*: Sending unvetted session information or free-form user notes to LLM endpoints could violate educational-only and privacy mandates.
   - *Recommended Adaptation*: In M4.4b/M4.4c (AI Session Debrief), construct a strictly typed `BehaviorFactPack` containing only:
     - Hashed session ID (`hashlib.sha256(owner_session_id.encode()).hexdigest()[:12]`).
     - Aggregated deterministic metrics: trade count, holding count, total return %, max drawdown %, cash weight %, portfolio concentration %.
     - Zero user PII, zero free-text input, zero external network training.
     - Enforce `TemplateSummarizer` fallback whenever Groq/Gemini API keys are absent or daily caps are reached.

---

## Alignment Summary Table

| Audit Item | Current State | Impact on Revised Plan (M4.4a – M4.5) |
| :--- | :--- | :--- |
| **1. Price Source** | `DatedQuoteService` queries `PriceBar` (with `QuoteSnapshot` fallback); rejects $>5$d stale or missing quotes; no invented prices. | **Clean match**. M4.4 order modal can directly use `DatedQuoteService` or existing `/orders` endpoint with explicit `as_of_date`. |
| **2. Ownership** | Anonymous `owner_session_id: str`; no JWT auth guards on M4 API. | **Compatible with Practice Mode**. Frontend can generate and persist `session_id` in `localStorage` or forward JWT user ID when signed in. |
| **3. Existing Endpoints** | `POST /portfolios`, `GET /portfolios/{id}`, `POST /portfolios/{id}/orders`, `GET /portfolios/{id}/analytics`, `GET /portfolios/{id}/equity-curve`. All wrapped in `ResponseEnvelope`. | **Ready**. M4.4a frontend can wire directly to these endpoints without backend modifications. |
| **4. Existing Analytics** | Reconstructs ledger state; computes $V_t$, returns, allocation, holdings P/L, drawdown, and volatility ($M \ge 3$). Unavailable stats typed. | **Clean match**. Supplies all numbers required for M4.4b deterministic behavior analysis. |
| **5. Benchmark Data** | **NO** Nifty 50 index bars in database; Nifty 50 not in `instrument` table. | **Requires Seed or Fallback**. Seed Nifty 50 daily bars into `price_bar` or label benchmark comparison `UNAVAILABLE` in charts. |
| **6. LLM Service** | **YES**. `LlmClient`, `GroqClient`, `GeminiClient`, `TemplateSummarizer`, banned-phrase validator, caps, and caching are built. | **Ready**. M4.4c debrief can plug directly into `SummaryService` and `TemplateSummarizer` with zero new LLM provider code. |
| **7. Glossary (M3)** | **NO**. `terms.yaml` is empty; `backend/app/api/v1/glossary.py` is an empty placeholder. | **Adaptation needed**. Use inline plain-language explanations in M4.4 UI instead of linking to `/terms/:slug`. |
| **8. Frontend Screens** | `Portfolio.tsx` is placeholder; `/portfolio` unmounted in `App.tsx`; `features.ts` has `portfolio` flagged `'in_development'`. | **Ready for M4.4a build**. Create practice portfolio screen inside `CustomerShell` and mount in `App.tsx`. |
| **9. Invariants & Tests** | Cash $\ge 0$, shares $\ge 0$, whole shares, append-only triggers, idempotency, concurrency row locking all pass 26/26 tests. | **Rock solid foundation**. Core execution and ledger invariants are fully protected against regression. |
| **10. Privacy & Safety** | Banned-word scanner rejects advice/predictions; fact packs contain no PII; no model training. | **Clean match**. Debrief prompt can enforce the educational-only mandate using existing guard patterns. |

---

**STOP AND AWAIT REVIEW**: Audit complete. Please review `docs/M4_ALIGNMENT.md` and confirm your approval or guidance for the next steps.

