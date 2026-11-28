# RegIntel Finance: Module 4 Public Contract Specification (Frozen)

- **Module**: Virtual Trading Simulator, Behaviour Analytics & Verified AI Debrief
- **Schema Version**: `1.0.0`
- **Status**: FROZEN & AUDITED (Approved for Production & Integration)

---

## 1. Overview and Scope

Module 4 provides a virtual portfolio simulation, deterministic performance and behavioural analytics, and a verified AI educational session debrief service for Indian equities.

Key principles enforced across this contract:
1. **Deterministic Double-Entry Ledger**: Virtual cash and equity holdings are strictly derived from an immutable, append-only transaction ledger.
2. **Deterministic Mathematics**: Every monetary quantity, fee, cost, return, and allocation uses Python `Decimal` with standardized rounding policies (paisa quantization `Decimal("0.01")` and four-decimal ratios `Decimal("0.0001")`).
3. **Verified Price Quotes**: Orders execute strictly against verified closing price bars from the M2 market data repository on or before the order date. Stale quotes beyond 5 calendar days are rejected; within 1–5 days (weekends/holidays) they execute with explicit warnings. Zero invented prices.
4. **Educational AI Debrief**: The LLM acts solely as a neutral educational coach explaining numbers provided in a structured `SessionFactPack`. It cannot supply external facts, recommend trades, predict future prices, or express investment advice. All outputs pass a deterministic 6-check verification engine before delivery.
5. **Privacy by Design**: The AI receives only a compact, anonymous fact pack carrying a SHA-256 hashed user ID. Zero email addresses, personal names, IP addresses, or free text fields are sent.

---

## 2. Shared Response Envelope

All Module 4 endpoints return responses encapsulated in the standard platform envelope:

```json
{
  "status": "ok",
  "data": { ... },
  "warnings": [],
  "request_id": "req-9b87df34...",
  "timestamp": "2026-11-17T09:30:00Z"
}
```

- `status`: `"ok"` on success; `"error"` or `"partial"` on handled failure.
- `data`: Typed payload object or array. `null` on failure.
- `warnings`: Array of human-readable warnings (e.g. `"STALE_QUOTE: Executed using quote from 2026-11-08 (2 days prior)"`, `"IDEMPOTENT_REPLAY: Duplicate client_order_id detected; returned original result"`).
- `request_id`: Tracing identifier for telemetry and audit.
- `timestamp`: UTC ISO-8601 execution timestamp.

---

## 2b. Ownership (AUTH-5)

- Every `/v1/portfolios` route needs a signed-in account. The owner is the account in the
  verified access token; no owner id or session id is accepted from the client (the old
  `owner_session_id` field and `X-Session-ID` header are gone).
- `portfolio`, `order`, `ledger_entry`, `holding`, `order_decision_snapshot` and
  `session_debrief` all carry `owner_user_id` (Alembic `0024_child_owner_columns`). Requests use
  an owner-scoped session (`OwnedDb`): every ORM query adds `owner_user_id = <caller>` inside
  the query. Another account's portfolio, order, export, report or debrief answers **404**,
  never 403.
- The append-only rules are unchanged for every existing column; the only update allowed on
  `ledger_entry` and `order_decision_snapshot` is setting `owner_user_id` once, from empty.
- Deleting the account deletes all of these rows. Debriefs are limited by
  `DEBRIEF_PER_USER_PER_HOUR` plus the shared AI limits.
- Rows from before accounts (no owner) are never returned; see `app/scripts/legacy_data.py`.

## 3. Public REST Endpoints

### 3.1 Portfolio Management

#### `POST /v1/portfolios`
Initializes a new virtual portfolio with baseline starting capital.
- **Request Body**:
  ```json
  {
    "starting_cash": "1000000.00",
    "base_currency": "INR"
  }
  ```
- **Response Data (`PortfolioResponse`)**:
  - `portfolio_id`: UUID string.
  - `base_currency`: Currency code (default `"INR"`).
  - `starting_cash`: Initial balance (`"1000000.00"`).
  - `cash`: Available virtual cash balance (`Decimal("0.01")`).
  - `version`: Monotonically increasing version counter.
  - `holdings`: Empty list on creation.

#### `GET /v1/portfolios/{portfolio_id}`
Retrieves active holdings and cash balance.
- **Path Parameter**: `portfolio_id` (UUID).
- **Response Data (`PortfolioResponse`)**: Active holdings with quantity, total cost, and weighted-average cost per share.

---

### 3.2 Simulated Order Execution

#### `POST /v1/portfolios/{portfolio_id}/orders`
Executes a simulated buy or sell order deterministically inside one row-locked SQL transaction.
- **Request Body (`CreateOrderRequest`)**:
  ```json
  {
    "client_order_id": "ord-client-uuid-001",
    "symbol": "RELIANCE",
    "side": "BUY",
    "quantity": 100,
    "as_of_date": "2026-11-10"
  }
  ```
- **Execution Constraints**:
  - `quantity`: Must be a positive whole integer ($q \in \mathbb{Z}^+$). Fractional shares rejected.
  - `side`: `"BUY"` or `"SELL"`. Short selling is strictly prohibited.
  - `as_of_date`: ISO date `YYYY-MM-DD`. Orders execute against closing price bar on or prior to this date.
  - `client_order_id`: Client-supplied idempotency key. Resubmissions return identical original fill and do not double-deduct cash or double-fill.
  - `fee`: Computed as $0.10\%$ ($0.001$) of gross notional + ₹20.00 flat fee, quantized to `Decimal("0.01")` via `ROUND_HALF_UP`.
- **Response Data (`OrderFillResponse`)**:
  - `order_id`: Server order UUID.
  - `client_order_id`: Client idempotency key.
  - `symbol`: Ticker symbol.
  - `side`: `"BUY"` or `"SELL"`.
  - `quantity`: Whole shares executed.
  - `execution_price`: Closing price per share (`Decimal("0.01")`).
  - `fee`: Total transaction fee (`Decimal("0.01")`).
  - `status`: `"FILLED"` or `"REJECTED"`.
  - `reject_reason`: Typed reason string if rejected (`"INSUFFICIENT_CASH"`, `"INSUFFICIENT_HOLDINGS"`, `"STALE_QUOTE_EXCEEDED"`, `"UNKNOWN_SYMBOL"`, `"INVALID_QUANTITY"`).
  - `cash_after`: Resulting available cash balance.
  - `holding`: Resulting position details (`quantity`, `avg_cost`, `total_cost`).

---

### 3.3 Portfolio Performance Analytics (M4.3)

#### `GET /v1/portfolios/{portfolio_id}/analytics`
Computes mark-to-market valuation, total returns, drawdown, volatility, and asset allocation.
- **Query Parameter**: `as_of_date` (optional, default current date).
- **Response Data (`PortfolioAnalyticsResponse`)**:
  - `starting_cash`: Initial balance ($V_0 = \text{₹10,00,000.00}$).
  - `current_cash`: Cash balance reconstructed from ledger deltas.
  - `invested_value`: Mark-to-market value $\sum (q_{i,t} \cdot p_{i,t})$.
  - `total_equity`: $V_t = cash_t + invested\_value$.
  - `total_return_amount`: $V_t - V_0$.
  - `total_return_pct`: $(V_t / V_0 - 1) \times 100$.
  - `max_drawdown_pct`: High-water mark drawdown $\max_t (1 - V_t / \max_{u \le t} V_u) \times 100$.
  - `annualized_volatility`: `StatisticItem` ($s \times \sqrt{252} \times 100$). Requires $\ge 3$ daily return observations; otherwise returns `status: "UNAVAILABLE"` with explanatory reason.
  - `allocation`: List of cash and equity weights with Hare-Niemeyer largest-remainder rounding strictly summing to $100.00\%$.
  - `holdings`: Table of active holdings with weighted-average cost, last price, market value, and unrealized P/L.

#### `GET /v1/portfolios/{portfolio_id}/equity-curve`
Retrieves daily equity curve time series for charts and visualization.
- **Response Data**: List of `EquityCurvePoint` (`date`, `equity`, `cash`, `invested_value`, `daily_return_pct`, `peak_equity`, `drawdown_pct`, `snapshot_version`).

---

### 3.4 Behaviour Analytics & Session Fact Pack (M4.4a)

#### `GET /v1/portfolios/{portfolio_id}/behaviour`
Calculates deterministic behavioural and concentration metrics.
- **Query Parameters**: `from_date`, `to_date`.
- **Response Data (`BehaviourAnalyticsResponse`)**:
  - `concentration`: Max single position weight, top-1 weight, top-3 weight, Herfindahl-Hirschman Index (HHI $\sum w_i^2$), days above 50% single stock, cash drag percentage.
  - `trading_activity`: Number of trades, total traded value, turnover ratio ($traded\_value / avg\_equity$), total fees, fee drag percentage ($fees / V_0 \times 100$).
  - `holding_periods`: Average and median holding duration of closed lots using FIFO lot matching (distinguished from weighted-average cost P&L).
  - `outcomes`: Realized P/L, unrealized P/L, win rate (requires $\ge 3$ closed lots; otherwise `UNAVAILABLE`), average win/loss.
  - `drawdown_timing`: Peak date, trough date, drawdown duration in calendar days.
  - `benchmark`: Excess return over NIFTY 50 benchmark index (or `UNAVAILABLE` if index bars unpopulated).
  - `citations`: Index of concise citation IDs (`v1`, `v2`, ...) mapped to verified numeric values.

#### `GET /v1/portfolios/{portfolio_id}/export`
Owner-authorized transparent data export.
- **Query Parameter**: `format=pack` (SessionFactPack JSON) or `format=ledger` (CSV transaction log).
- **Header**: Content-Disposition attachment download.

---

### 3.5 AI Session Debrief Service (M4.4b)

#### `POST /v1/portfolios/{portfolio_id}/debrief`
Generates a verified educational AI debrief grounded in the session fact pack.
- **Request Body (`CreateDebriefRequest`)**:
  ```json
  {
    "tier": "BEGINNER",
    "from_date": "2026-11-01",
    "to_date": "2026-11-10",
    "force_refresh": false
  }
  ```
- **Fallback Execution Chain**:
  1. Primary: Groq Llama-3.3-70b-versatile (temperature 0.1, JSON schema mode).
  2. Retry: On schema/verification failure, 1 automated retry with stricter constraints.
  3. Secondary Fallback: Gemini 2.5 Flash.
  4. Deterministic Last Resort: `TemplateDebriefSummarizer` (guaranteed zero downtime, zero network dependency).
- **Response Data (`SessionDebriefResponse`)**:
  - `debrief_id`: UUID.
  - `tier`: `"BEGINNER"` or `"EXPERT"`.
  - `content`: Structured `DebriefContentJson` containing:
    - `what_happened`: Bullets summarizing equity, starting capital, returns, fees.
    - `how_portfolio_behaved`: Bullets detailing volatility, drawdown size and timing.
    - `concentration_and_diversification`: Bullets detailing asset weights, cash drag, HHI.
    - `trading_activity_and_costs`: Bullets detailing turnover and fee drag.
    - `key_learning_points`: Exactly 2 educational concept cards selected strictly from the 15 whitelisted glossary terms.
  - `what_was_sent`: Complete `SessionFactPack` transparently surfaced to the user.
  - `educational_disclaimer`: Mandatory persistent notice (`"Virtual trading for learning. Not investment advice."`).
  - `ai_notice`: `"AI-generated from the data shown; may contain errors"`.
  - `source_path`: `"cache"`, `"groq"`, `"gemini"`, or `"template"`.

---

## 4. Glossary Whitelist (Educational Terms)

The AI debrief validator enforces that educational concept recommendations must draw exclusively from this 15-term whitelist:

1. `diversification`
2. `concentration-risk`
3. `volatility`
4. `drawdown`
5. `benchmark`
6. `turnover`
7. `transaction-costs`
8. `holding-period`
9. `realized-and-unrealized-profit`
10. `position-sizing`
11. `cash-allocation`
12. `return`
13. `risk`
14. `rebalancing`
15. `market-capitalization`

Any debrief attempting to introduce unlisted or speculative terms (e.g. crypto, options, shorting, leverage) is rejected by the verification engine.

---

## 6. Beginner Enhancements Specification (M4.6 to M4.10)

### 6.1 Simulation Clock & Replay Mode (M4.7)
- **Clock Authority**: A single function `get_view_date(portfolio, session)` governs all point-in-time queries.
  - `LIVE_PRACTICE`: Returns the latest verified market data date.
  - `REPLAY`: Returns the portfolio's active `sim_date`.
- **Zero Look-Ahead Invariant**: Every reader (quotes, analytics, price history, debrief fact pack) accepts an `as_of` parameter and filters strictly by `trade_date <= as_of`.
- **Non-Point-in-Time Disclosures**: Provider fundamentals, shareholding, size buckets, and index constituents are omitted in replay mode with the explicit disclosure:
  > *"Company financials are not available in replay because free sources only provide today's figures."*

### 6.2 Return Attribution & Multi-Baseline Engine (M4.8)
- **Deterministic Brinson Contributions**: For each stock, daily contribution $C_{i,t} = w_{i,t-1} \cdot r_{i,t}$. Sum of contributions plus fee drag reconciles to total return to the exact paisa.
- **Market vs. Own Move Split**: Market move part = $\beta \times \text{Nifty 50 return}$, estimated using trailing 250 trading days ($\ge 200$ observation pairs required; else labelled `UNAVAILABLE`).
- **Benchmark Decomposition**: Difference vs Nifty 50 split into Cash Held (drag in rising markets, cushion in falling markets), Trading Costs (brokerage + flat fees), and Stock Selection & Timing (remainder).
- **Multi-Baseline Comparison**: Portfolio plotted against (a) Nifty 50 buy-and-hold with zero fees; (b) "Your first buys, left alone" (initial day's positions frozen); (c) 100% Cash.

### 6.3 Decision Journal, Order Snapshots & Debrief v2 (M4.9)
- **Quick Decision Capture**: Optional order intent capture (rationale chips, planned holding horizon, optional private note). Never blocks order submission.
- **Immutable Order Snapshots**: Appends point-in-time visible metrics, pre/post weights, and reasons to `order_decision_snapshot`. Protected by SQLite ABORT trigger and SQLAlchemy `before_update` hook.
- **Privacy Assurance**: Private notes are strictly omitted from fact packs by default; masked with regex for email/phone/PAN when opted in.
- **Debrief v2 7-Section Structure**: Generates standardized sections with zero evaluative or grading words (`mistake`, `good`, `bad`, `right`, `wrong`, `should`, `luck`, `skill`).

### 6.4 Optional Extras Behind Feature Flags (M4.10)
- **Feature Flags**: Controlled via `Settings` (`FEATURE_PRACTICE_GOALS`, `FEATURE_HINDSIGHT_STRESS`, `FEATURE_TEACHER_EXPORT`). Disabled endpoints return `403 Forbidden`.
- **Owner-Only Security**: All extra endpoints strictly enforce `verify_portfolio_owner`.
- **Practice Goals Library**: Factual educational checklists (Sector Diversification, Single-Stock Cap, Cash Cushion, Cost Discipline). Zero scores, points, or streaks.
- **Hindsight Stress View**: Replays current holding allocation weights across historical shock periods (2020 March Pandemic, 2021-2022 Rate Hike, June 2024 Election Volatility) with prominent *"Looking back, not a forecast"* disclaimer and missing-data guards.
- **Teacher / Self-Review Printable Export**: Clean HTML report with `@media print` CSS rules, decision journal log, and statutory SEBI (Research Analysts) Regulations, 2014 disclaimers.
