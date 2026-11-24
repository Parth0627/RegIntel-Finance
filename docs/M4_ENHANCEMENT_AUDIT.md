# RegIntel Finance - M4.6a Portfolio Enhancement Audit (Feasibility Audit)

**Audit Date**: November 2026  
**Scope**: Feasibility and architectural audit for Virtual Portfolio enhancements: M4.6 (Guided Setup, Beginner Order Ticket, Impact Preview, Health Panel), M4.7 (Historical Replay Mode), M4.8 (Attribution & Baselines), and M4.9 (Decision Journal & Debrief v2).  
**Constraint**: Audit only — zero code modifications made.

---

## 1. Price History & Replay Universe

### Current State
- **Total Instruments in System**: 71 instruments (70 active equities + 1 benchmark index `NIFTY 50`).
- **Total Daily Price Bars in Database**: 79,136 bars stored in `price_bar`.
- **Date Range**: `2021-11-22` to `2026-11-20` (exactly **5.0 continuous years** / 1,237 trading sessions).
- **5-Year Continuous History Coverage**: **57 out of 70 corporate equities** possess the full 1,237 consecutive daily bars with zero missing dates between trading days.
- **Excluded / Sub-5-Year Stocks (14 IPOs & Recent Listings)**:
  - `DCXINDIA` (listed Nov 2022, 992 bars)
  - `KAYNES` (listed Nov 2022, 985 bars)
  - `INOXGREEN` (listed Nov 2022, 984 bars)
  - `GENSOL` (listed Jul 2023, 836 bars)
  - `EMSLIMITED` (listed Sep 2023, 782 bars)
  - `TATATECH` (listed Nov 2023, 735 bars)
  - `KRYSTAL` (listed Mar 2024, 655 bars)
  - `PREMIERENE` (listed Sep 2024, 545 bars)
  - `HYUNDAI` (listed Oct 2024, 509 bars)
  - `WAAREEENER` (listed Oct 2024, 505 bars)
  - `SWIGGY` (listed Nov 2024, 494 bars)
  - `VIKRAMSOLR` (listed Aug 2025, 303 bars)
  - `TATAMOTORS` (listed Nov 2025, 248 bars under new ticker structure)
  - `SAEL` (listed Nov 2026, 12 bars)

### Adjustment Settings (Splits, Bonuses, Dividends)
- In `backend/app/scripts/ingest_price_history.py`, daily bars are pulled via Yahoo Finance (`yfinance`) with:
  ```python
  df = yf.download(ticker, period="5y", interval="1d", auto_adjust=True)
  ```
- In `PriceBar`, `adjusted=True` and `source='yfinance'`.
- In `yfinance`, setting `auto_adjust=True` adjusts Open, High, Low, and Close for **both stock splits/bonuses and cash dividends**. Prices are therefore backward-adjusted total return equivalents.

### Proposed Replay Universe (40 Stocks, 14 Diverse Sectors, Large & Mid/Small Caps)
All 40 stocks below possess continuous daily bars starting **2021-11-22**:

| # | Symbol | Company Name | Sector | Size Bucket | First Available Date |
|---|---|---|---|---|:---:|
| 1 | `M&M` | Mahindra & Mahindra Ltd. | Automobile and Auto Components | LARGE | 2021-11-22 |
| 2 | `ASHOKLEY` | Ashok Leyland Ltd. | Automobile and Auto Components | MID | 2021-11-22 |
| 3 | `BHARATFORG` | Bharat Forge Ltd. | Automobile and Auto Components | MID | 2021-11-22 |
| 4 | `EXIDEIND` | Exide Industries Ltd. | Automobile and Auto Components | SMALL | 2021-11-22 |
| 5 | `LT` | Larsen & Toubro Ltd. | Construction | LARGE | 2021-11-22 |
| 6 | `ULTRACEMCO` | UltraTech Cement Ltd. | Construction Materials | LARGE | 2021-11-22 |
| 7 | `TITAN` | Titan Company Ltd. | Consumer Durables | LARGE | 2021-11-22 |
| 8 | `DIXON` | Dixon Technologies (India) Ltd. | Consumer Durables | MID | 2021-11-22 |
| 9 | `AMBER` | Amber Enterprises India Ltd. | Consumer Durables | SMALL | 2021-11-22 |
| 10 | `CENTURYTEX` | Century Textiles & Industries Ltd. | Consumer Durables | SMALL | 2021-11-22 |
| 11 | `AIAENG` | AIA Engineering Ltd. | Capital Goods | SMALL | 2021-11-22 |
| 12 | `APARINDS` | Apar Industries Ltd. | Capital Goods | SMALL | 2021-11-22 |
| 13 | `KEC` | KEC International Ltd. | Capital Goods | SMALL | 2021-11-22 |
| 14 | `SUZLON` | Suzlon Energy Ltd. | Capital Goods | SMALL | 2021-11-22 |
| 15 | `HINDUNILVR` | Hindustan Unilever Ltd. | Fast Moving Consumer Goods | LARGE | 2021-11-22 |
| 16 | `ITC` | ITC Ltd. | Fast Moving Consumer Goods | LARGE | 2021-11-22 |
| 17 | `RADICO` | Radico Khaitan Ltd. | Fast Moving Consumer Goods | SMALL | 2021-11-22 |
| 18 | `JYOTHYLAB` | Jyothy Labs Ltd. | Fast Moving Consumer Goods | SMALL | 2021-11-22 |
| 19 | `CREDITACC` | CreditAccess Grameen Ltd. | Financial Services | SMALL | 2021-11-22 |
| 20 | `EQUITASBNK` | Equitas Small Finance Bank Ltd. | Financial Services | SMALL | 2021-11-22 |
| 21 | `KVB` | Karur Vysya Bank Ltd. | Financial Services | SMALL | 2021-11-22 |
| 22 | `RBLBANK` | RBL Bank Ltd. | Financial Services | SMALL | 2021-11-22 |
| 23 | `SUNPHARMA` | Sun Pharmaceutical Industries Ltd. | Healthcare | LARGE | 2021-11-22 |
| 24 | `LUPIN` | Lupin Ltd. | Healthcare | MID | 2021-11-22 |
| 25 | `MAXHEALTH` | Max Healthcare Institute Ltd. | Healthcare | MID | 2021-11-22 |
| 26 | `WOCKPHARMA` | Wockhardt Ltd. | Healthcare | MICRO | 2021-11-22 |
| 27 | `PERSISTENT` | Persistent Systems Ltd. | Information Technology | MID | 2021-11-22 |
| 28 | `COFORGE` | Coforge Ltd. | Information Technology | MID | 2021-11-22 |
| 29 | `AFFLE` | Affle (India) Ltd. | Information Technology | SMALL | 2021-11-22 |
| 30 | `BSOFT` | Birlasoft Ltd. | Information Technology | SMALL | 2021-11-22 |
| 31 | `ADANIENT` | Adani Enterprises Ltd. | Metals & Mining | LARGE | 2021-11-22 |
| 32 | `TATASTEEL` | Tata Steel Ltd. | Metals & Mining | LARGE | 2021-11-22 |
| 33 | `RELIANCE` | Reliance Industries Ltd. | Oil Gas & Consumable Fuels | LARGE | 2021-11-22 |
| 34 | `COALINDIA` | Coal India Ltd. | Oil Gas & Consumable Fuels | LARGE | 2021-11-22 |
| 35 | `NTPC` | NTPC Ltd. | Power | LARGE | 2021-11-22 |
| 36 | `POWERGRID` | Power Grid Corporation of India Ltd. | Power | LARGE | 2021-11-22 |
| 37 | `GREENPOWER` | Orient Green Power Company Ltd. | Power | MICRO | 2021-11-22 |
| 38 | `KPIGREEN` | KPI Green Energy Ltd. | Power | MICRO | 2021-11-22 |
| 39 | `ADANIPORTS` | Adani Ports and SEZ Ltd. | Services | LARGE | 2021-11-22 |
| 40 | `TATACOMM` | Tata Communications Ltd. | Telecommunication | MID | 2021-11-22 |

---

## 2. Time Handling & Future-Data Leak Audit

Does every service accept an explicit `as_of` date, or do functions call `now` / read the latest database record?

### Analysis per Component
1. **`DatedQuoteService` (`backend/app/services/m4_portfolio/quote_service.py`)**:
   - Accepts explicit `as_of_date_str`.
   - Strictly queries `PriceBar.trade_date <= target_date`.
   - **Leak Risk**: Zero, provided `as_of_date_str` is supplied.
2. **`PortfolioAnalyticsService` (`backend/app/services/m4_portfolio/analytics_service.py`)**:
   - Accepts optional `as_of_date_str`.
   - **Leak Vulnerability (line 68)**: If `as_of_date_str` is omitted, it executes:
     `latest_bar_date = session.scalar(select(func.max(PriceBar.trade_date)))`
     This resolves to `2026-11-20` (the future-most record in the DB), which would leak years into the future during a 2022/2023 replay session.
3. **`BehaviourAnalyticsService` (`backend/app/services/m4_portfolio/behaviour_service.py`)**:
   - Accepts `from_date` and `to_date`.
   - **Leak Vulnerability (line 118)**: Sets `as_of_now = datetime.now()`. If `to_date` is omitted, it falls back to the host wall-clock date.
4. **`SessionDebriefService` (`backend/app/services/m4_portfolio/debrief_service.py`)**:
   - Calls `datetime.now(timezone.utc)` for debrief creation timestamps and daily token rate limit resets.
5. **Scorecard & Market Metrics (`backend/app/services/market/parameters.py`)**:
   - `FundamentalSnapshot` table has a **unique constraint on `(instrument_id, metric_key)`**.
   - It stores **only the latest 2024–2026 snapshot**. There is zero historical depth.
   - Calling parameter resolution in a replay mode would fetch modern 2026 P/E, Margins, and Debt for a 2022 portfolio.
6. **Shareholding Snapshots (`backend/app/models/market.py`)**:
   - Stored with `quarter_end`. If queried without filtering `quarter_end <= sim_date`, future promoter/FII holdings leak.
7. **Size Bucket & Index Membership (`backend/app/models/instruments.py`)**:
   - `size_bucket` (`LARGE`, `MID`, `SMALL`, `MICRO`) is stored as static columns on `instrument`. It reflects current classifications, not historical 2022 size buckets.
8. **Chatbot Context (`backend/app/services/m3_learning/`)**:
   - Chat context pulls latest stock profile if not constrained by simulation date.

---

## 3. Fundamentals and Ownership in Replay

- **Are provider fundamentals point-in-time?**:
  **NO**. Provider fundamentals in `fundamental_snapshot` have a unique constraint on `(instrument_id, metric_key)`. Only one row per metric per company exists in the entire database (the latest snapshot).
- **Confirmation**:
  Provider fundamentals **CANNOT be used in historical replay**.
- **Rule for Replay Mode**:
  In Replay Mode, parameter scorecards and fundamental cards must display:
  `"Historical fundamental snapshot not available for replay date {sim_date}"` (or hide fundamentals and focus strictly on price action, volume, volatility, and ledger accounting).

---

## 4. Execution Price & Market Holidays

- **Price Resolution**: Orders strictly execute at **`PriceBar.close` (the verified dated closing price)**, not an intraday quote.
- **Market Holidays & Weekends**:
  - `DatedQuoteService` allows a permissible staleness threshold of up to **5 calendar days** (`threshold = 5`).
  - If a user places an order on a Saturday, Sunday, or market holiday (e.g. Diwali, Republic Day), the engine matches the latest available prior closing bar, executes with `is_stale=True`, and issues a warning:
    `"STALE_QUOTE: Executed using latest available closing quote from {trade_dt} ({days_diff} calendar days prior to {as_of_date_str})"`.
  - If the gap exceeds 5 calendar days, the order is rejected with:
    `"STALE_QUOTE_EXCEEDED: Most recent verified quote for {symbol} is from {trade_dt}, exceeding the 5-day staleness threshold"`.
  - If no bar exists on or before the order date (e.g. attempting to trade an unlisted IPO), the order is rejected with `MISSING_QUOTE`.

---

## 5. Corporate Actions (Splits, Bonuses, Dividends)

- **Current Architecture**:
  - The ledger schema (`LedgerEntry`) only records `cash_delta`, `qty_delta`, `price`, and `fee`.
  - There is no corporate actions ledger, no dividend cash credit engine, and no share split multiplier table.
- **Impact of `auto_adjust=True`**:
  - Because `PriceBar` data was downloaded with `auto_adjust=True`, historical prices in `price_bar` are **already backward-adjusted for all historical splits and dividends**.
- **What breaks if a replay crosses an event?**:
  - Because the database prices are already in post-split equivalent rupees, if a stock underwent a 10:1 split in 2023:
    1. Pre-2023 prices in `price_bar` are already scaled down by 10x.
    2. An order placed in 2022 buys shares at the modern split-adjusted price.
    3. The holdings quantity remains at the purchased amount (e.g. 100 shares).
    4. When simulation clock advances past the real-world split date, no new shares are added to `holding`, but the price continues in the same split-adjusted unit.
  - **Result**: Portfolio equity remains mathematically continuous because prices are consistently adjusted throughout the entire 5-year series. However, nominal share counts reflect split-adjusted quantities rather than historical pre-split nominal shares.

---

## 6. Order Metadata Extensibility

- **Can orders store extra fields (reason, planned holding period, decision snapshot JSON)?**:
  **YES**, completely safely.
- **Why it will not break the ledger or idempotency**:
  1. `Order` is the operational envelope and intent record; `LedgerEntry` is the immutable financial double-entry log.
  2. Adding nullable columns to `Order` (`reason: String(255)`, `planned_holding_period: String(50)`, `decision_snapshot_json: Text`) requires a simple Alembic migration on table `order`.
  3. `LedgerEntry` remains untouched (`entry_id`, `portfolio_id`, `order_id`, `cash_delta`, `qty_delta`, `price`, `fee`, `created_at`).
  4. Database append-only triggers (`trg_no_update_ledger_entry`, `trg_no_delete_ledger_entry`) apply exclusively to `ledger_entry`, so modifying `Order` metadata during creation does not trigger ledger invariants.
  5. Idempotency is enforced by the unique constraint on `(portfolio_id, client_order_id)`. The stored fill simply returns the recorded metadata upon replay.

---

## 7. Sectors and Size Data Completeness

- **Sector & Industry Completeness**: **100% complete** across all 70 corporate equities.
  - `Capital Goods`: 16
  - `Financial Services`: 11
  - `Information Technology`: 7
  - `Automobile and Auto Components`: 7
  - `Power`: 5
  - `Fast Moving Consumer Goods`: 4
  - `Healthcare`: 4
  - `Consumer Durables`: 4
  - `Oil Gas & Consumable Fuels`: 2
  - `Telecommunication`: 2
  - `Construction`: 2
  - `Metals & Mining`: 2
  - `Services`: 2
  - `Construction Materials`: 1
  - `Consumer Services`: 1
- **Size Bucket Completeness**: **100% complete** across all 70 equities:
  - `LARGE`: 27
  - `MID`: 13
  - `SMALL`: 20
  - `MICRO`: 10
- *(The single record with `None` sector is `inst-nifty-demo` (`NIFTY 50 Index`), which is an index, not an equity).*
- **Fitness for Health Panel (M4.6)**: 100% ready. The portfolio health panel can immediately aggregate sector concentration, single-stock concentration, cash cushion, and market cap diversification without any missing data.

---

## 8. Frontend Components Subject to Change

1. **`CreatePortfolioModal.tsx`**:
   - Current: Only accepts `name`, `starting_cash` (default 10,00,000).
   - Needs: Mode toggle (`Live Simulation` vs `Historical Replay`), Scenario picker / Start Date selector for replay mode, and guided starter capital selector.
2. **`OrderTicketModal.tsx`**:
   - Current: Raw numeric inputs (`symbol`, `side`, `quantity`, `as_of_date`), defaults date to `new Date()`.
   - Needs:
     - Beginner mode ("Invest ₹X" or whole share counter with instant rupee total).
     - Impact preview card (Cash before $\rightarrow$ after, Allocation before $\rightarrow$ after, Diversification impact warning).
     - Decision journal fields (`reason` dropdown/text, `planned_holding_period`).
     - Simulation clock lock: in Replay Mode, date is locked to the portfolio's active `sim_date` (user cannot choose a future date).
3. **`PortfolioHeader.tsx`**:
   - Needs: Simulation clock banner in Replay Mode showing the current virtual date, "Step Forward (1 Day / 1 Week / 1 Month)" buttons, and scenario goal checklist.
4. **`HoldingsTable.tsx` & `AnalyticsTab.tsx`**:
   - Needs: Health panel integration (Concentration warnings, Cash cushion indicator, Sector distribution bar).

---

## 9. Simulation Clock Architecture & Time Guard

### Recommended Schema Additions (`portfolio` table)
```python
mode: Mapped[str] = mapped_column(String(20), nullable=False, default="LIVE")  # 'LIVE' or 'REPLAY'
sim_date: Mapped[date | None] = mapped_column(Date, nullable=True)             # Active simulation clock date
scenario_id: Mapped[str | None] = mapped_column(String(50), nullable=True)     # E.g. 'scenario_2022_inflation'
```

### Central Time-Guard Function
Every single reader (quote lookup, order preview, order execution, analytics, debrief fact pack) must invoke a centralized time guard:

```python
def resolve_simulation_time(portfolio: Portfolio, requested_date_str: str | None = None) -> date:
    """Enforces strict point-in-time constraints and prevents future-data leaks."""
    if portfolio.mode == "REPLAY":
        sim_clock = portfolio.sim_date
        if not sim_clock:
            raise ValueError(f"Replay portfolio '{portfolio.portfolio_id}' has no sim_date configured")
        
        if requested_date_str:
            req_date = datetime.strptime(requested_date_str, "%Y-%m-%d").date()
            if req_date > sim_clock:
                raise ValueError(
                    f"FUTURE_DATA_LEAK: Requested date {req_date} exceeds active replay date {sim_clock}"
                )
            return req_date
        return sim_clock

    # LIVE mode: clamp to requested date or today
    if requested_date_str:
        return datetime.strptime(requested_date_str, "%Y-%m-%d").date()
    return datetime.now(timezone.utc).date()
```

---

## 10. Audit Summary Table

| Item | Current State | Impact | Recommendation |
|---|---|---|---|
| **1. Price History** | 79,136 bars from `2021-11-22` to `2026-11-20`. 57 stocks have 5 full continuous years. | **Zero gaps** for 57 stocks. 14 recent IPOs lack 5y history. | Define proposed replay universe of **40 large and mid/small caps** with 5y history. Filter out recent IPOs from replay scenarios. |
| **2. Price Adjustments** | `auto_adjust=True` in yfinance; `adjusted=True` in DB. | Prices reflect total return split/dividend adjustments throughout. | Safe for continuous equity curves; share counts represent split-adjusted equivalents. |
| **3. Fundamentals Point-in-Time** | `fundamental_snapshot` has unique constraint on `(instrument_id, metric_key)`. Only latest snapshot stored. | **Severe future leak** if queried during historical replay. | **Strictly disable provider fundamentals in Replay Mode**. Display replay notice: *"Fundamentals reflect latest snapshot; unavailable in replay"*. |
| **4. Execution Price** | `DatedQuoteService` uses `PriceBar.close` with $\le 5$d staleness window. | Deterministic execution without invented prices. | Keep `DatedQuoteService`. Lock order `as_of_date` to `sim_date` in replay. |
| **5. Time Handling in Analytics** | `analytics_service.py` defaults to `func.max(PriceBar.trade_date)` if date omitted. | Leaks future price bars up to 2026-11-20 if date is null. | Mandate `resolve_simulation_time()` guard across all analytics and behaviour queries. |
| **6. Order Metadata** | `Order` table has standard fields; `LedgerEntry` has double-entry deltas. | Needs fields for decision journal without ledger disruption. | Add `reason`, `planned_holding_period`, and `decision_snapshot_json` to `Order` table. Leave `LedgerEntry` untouched. |
| **7. Sector & Size Completeness** | 100% complete across all 70 equities (27 Large, 13 Mid, 20 Small, 10 Micro; 14 sectors). | Pristine data foundation for Health Panel. | Implement Health Panel in M4.6 with sector concentration and market cap distribution. |
| **8. Frontend Order Flow** | `OrderTicketModal` defaults to `new Date()` and raw share quantity. | Novice users face arithmetic friction and risk future date leakage. | Implement Beginner Order Ticket with rupee budgeting, impact preview, and locked `sim_date`. |
| **9. Simulation Clock** | No replay mode or clock columns on `Portfolio`. | Replay mode cannot track user time advancement. | Add `mode`, `sim_date`, `scenario_id` to `Portfolio` and provide a step-forward API endpoint. |

---

**AUDIT COMPLETE — AWAITING REVIEW**
- **Replay Universe Size**: **40 stocks** (14 sectors, Large, Mid, Small, Micro).
- **Available Year Range**: **5 full continuous years** (`2021-11-22` to `2026-11-20`, 1,237 trading sessions).
