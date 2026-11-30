# RegIntel Finance: Complete Project Context

This file describes the whole RegIntel Finance project, from the problem it addresses to how
every module works, how it was tested, what the results were, and what is still open. It is
written as background context: a reader (human or language model) should be able to understand
the project fully from this file alone.

**Evidence labels used below**
- **[Measured]**: produced by code in the repository (tests, evaluation scripts, database counts).
- **[Reported]**: stated in a module report in `docs/`. These include small human studies whose
  raw records are in `eval/`, but the repository does not show who ran them; confirm with the team
  before citing them as human-subject results.
- **[Design]**: an intended choice from the specification that is not fully in the running system.

Snapshot date: 30 November 2026 (repository branch `main`, after merge of pull request #1).

---

## 1. Project identity

| Item | Value |
|---|---|
| Name | RegIntel Finance |
| Full title | Evidence-Grounded Regulatory Filing Knowledge Graph and Financial Learning Platform |
| Domain | Financial NLP, knowledge graphs, evidence-grounded AI, retrieval-augmented generation, financial education |
| Institution | DCET, MIT World Peace University (MIT-WPU), Pune, India |
| Guide | Dr. Sarika Bobde |
| Team and module ownership | Parth Pandya (M1 Corporate Intelligence), Yash Parkhi (M2 Comparison and Dashboard), Shreya Pawar (M3 Financial Terms), Artham Sinha (M4 Virtual Portfolio) |
| Build period | October to November 2026 |
| Repository | `github.com/arthamsinha/Capstone` (default branch `main`) |
| Type | Full-stack web application (Python FastAPI backend, React TypeScript frontend) |

One-sentence summary: RegIntel Finance turns long Indian regulatory filings and market data into
verified facts, a company knowledge graph, safe side-by-side comparisons, a grounded financial
terms tutor and a virtual-money practice portfolio, where every number can be traced back to its
source and no output ever gives investment advice.

---

## 2. Problem statement

Important facts about Indian listed and IPO-bound companies are spread across very long
regulatory filings (Draft Red Herring Prospectus, Red Herring Prospectus, prospectus, annual
reports), dense multi-page tables and dated market data. An ordinary reader faces four problems:

1. **Findability.** Ownership, subsidiaries, promoters, customers and suppliers, revenue mix,
   risks and use of IPO proceeds are buried in hundreds of pages.
2. **Verifiability.** Most AI tools answer without a trustworthy path back to the exact page and
   passage, so answers cannot be checked.
3. **Comparability.** Numbers from two companies are often not comparable (annual vs quarterly,
   consolidated vs standalone, lakh vs crore, different sectors), and tools compare them anyway.
4. **Learnability.** Beginners meet jargon (PAT margin, promoter holding, P/E) with no link to the
   company in front of them and no safe place to practise.

**Target users:** retail investors and learners in India, students of finance, and analysts who
need verifiable facts quickly. A separate administrator role curates data and the glossary.

**Regulatory context:** in India, investment advice and research reports are regulated by SEBI
(Securities and Exchange Board of India). The platform is strictly educational: it is not a
SEBI-registered adviser or research analyst, and it never recommends buying, selling or holding.

---

## 3. Objectives and scope

### 3.1 Objectives
1. Ingest regulatory filings and extract typed financial metrics and corporate relationships,
   each bound to an evidence record (document version, page, text span, bounding box).
2. Accept a fact only after deterministic validation and, where needed, human review.
3. Build a company knowledge graph from accepted facts only.
4. Compare companies parameter by parameter with explicit warnings, never with a single score.
5. Explain financial terms with real, sourced company examples and safe conversational answers.
6. Let users practise investing with virtual money on real historical prices, with exact
   accounting and an educational, verified AI debrief.
7. Keep every AI output grounded in data the system already holds, and verify it before display.

### 3.2 In scope
- Indian companies with public English filings; text PDFs first, OCR fallback for scanned pages.
- Annual financial metrics, shareholding, key people and corporate relationships.
- End-of-day (daily close) market prices; virtual trading at closing prices.
- A curated financial glossary (about 80 terms) and a terms chatbot.
- Real user accounts, roles (customer and administrator) and per-user data isolation.

### 3.3 Out of scope (deliberate non-goals)
- Price prediction, forecasts, target prices, ratings or any buy/sell/hold recommendation.
- Live trade execution or connection to a real brokerage account for orders.
- Model training or fine-tuning (all language models are used through APIs, unchanged).
- Broad multilingual support (the chatbot handles English, Hindi and Hinglish questions only).
- Intraday or tick-level data.

---

## 4. Core design principles

1. **Evidence first.** No fact is accepted without its document version, page and text span.
2. **Separate generation from acceptance.** Rules, NER and language models only *propose*
   candidates; deterministic validators and humans *accept*.
3. **Deterministic mathematics.** Every number shown comes from validated data and is computed
   with Python `Decimal` inside database transactions, never from language-model prose.
4. **Abstain when unsupported.** "Not available" and "I cannot support this from the filings" are
   valid answers; missing data is never estimated or forward-filled.
5. **Explicit warnings** for mixed periods, bases, units, sectors or data sources.
6. **Language model as writer, not source.** A model only rewrites a compact fact pack built from
   the database; every number in its output is checked against that pack, and failures fall back
   to a deterministic template.
7. **No advice, ever.** Banned-phrase lists, intent routing and schema rules (no field may be
   named `score`, `rank`, `rating`, `verdict` or `recommendation`) enforce this.
8. **Privacy by construction.** Personal data is masked before any external model call; user
   identifiers sent to models are one-way hashed.
9. **Reproducibility.** Versioned corpus, migrations, seeded data, recorded test fixtures.

---

## 5. System architecture

### 5.1 High-level view

```
                 Browser (React + TypeScript, Vite)
   Customer pages: Home, Market Overview, Company Intelligence, Compare & Ask,
                   Stock page, Financial Terms, Virtual Portfolio, Account
   Admin console:  Overview, Review Queue, Ingestion, Coverage, Requests, Health,
                   Data Sources, Users, Glossary, Unknown Terms, Chatbot Feedback/Usage
                                   |
                         HTTPS  /v1/* (JSON, response envelope)
                                   |
                     FastAPI application (Python 3.11+)
   Auth and guards | M1 filings & facts | M2 market, compare, Q&A | M3 terms & chat |
   M4 portfolios   | Admin users & curation | LLM layer (Groq -> Gemini -> template)
                                   |
        +--------------------------+---------------------------+
        |                          |                           |
  Relational database       In-memory company graph     File storage
  (SQLite in the running     (rebuilt from accepted       (content-addressed
   system; PostgreSQL +       facts at API start;          original PDFs,
   pgvector is the            Neo4j projection is          page images)
   designed target)           the designed option)
                                   |
         External services: Angel One SmartAPI (prices), Yahoo Finance (fallback prices),
         Groq (Llama 3.3 70B), Google Gemini (2.5 Flash), SMTP email (Brevo)
```

### 5.2 Technology stack

| Layer | Technology |
|---|---|
| Frontend | React 18, TypeScript 5, Vite 5, Tailwind CSS 3 (driven by design tokens), ECharts 6 (charts), Cytoscape.js (graph), in-app PDF/evidence viewer |
| Backend | Python 3.11+, FastAPI, Pydantic v2, SQLAlchemy 2 (sync and async), Alembic (24 migrations) |
| Parsing | Docling with RapidOCR/Tesseract fallback; page-by-page streaming |
| Entity tooling | spaCy EntityRuler patterns (with a pure-Python fallback engine), RapidFuzz |
| Embeddings and retrieval | BAAI `bge-small-en-v1.5` (384 dimensions) dense vectors + lexical full-text search, fused with Reciprocal Rank Fusion |
| Language models | Groq (Llama 3.3 70B Versatile) primary, Google Gemini 2.5 Flash fallback, deterministic templates last; called over HTTPS with `httpx` and JSON-schema-constrained output |
| Database | SQLite (running system, WAL mode, foreign keys on); PostgreSQL + pgvector is the designed production target |
| Graph | In-memory graph store built from accepted facts (running system); Neo4j projection via transactional outbox is implemented as a design option |
| Jobs | Long tasks run in the API process or from scripts; Celery + Redis exist in the scaffold but carry only a ping task |
| Auth | JWT (HS256) access tokens, rotating opaque refresh tokens in an httpOnly cookie, bcrypt password hashing, email one-time codes |
| Email | SMTP (Brevo relay); console, memory and file backends for development and tests |
| Testing | pytest (backend), Vitest + Testing Library (frontend units), Playwright (browser end-to-end) |
| Infrastructure | Docker Compose files for postgres, redis, neo4j, api, worker, frontend; local development with Vite proxying `/v1` to the API |

### 5.3 Shared API contract
Every endpoint returns one response envelope:

```json
{
  "schema_version": "1.0",
  "request_id": "uuid",
  "corpus_version": "string",
  "as_of": "ISO-8601 datetime",
  "status": "ok | partial | error | stale",
  "warnings": [{"code": "string", "message": "string"}],
  "evidence_ids": ["string"],
  "data": {}
}
```

Errors use the same envelope with `data.error_code`, `data.message` and `data.details`.
The API exposes 112 operations under `/v1` (method + path pairs) **[Measured]**.

### 5.4 Provenance model (applies to every number)
Each value carries `value` (Decimal), `unit`, `period`, `basis`, `as_of`, `source_name`,
`provenance_class` and `quality_flags`. Provenance classes, strongest to weakest:

1. `FILING_VERIFIED`: extracted from a filing and validated; only these get a "verified from
   filing" badge and an evidence link to the page.
2. `CSV_IMPORTED`: from official exchange lists or shareholding disclosures.
3. `PROVIDER_REPORTED`: from market data providers (Angel One, Yahoo Finance).
4. `DERIVED`: computed from other values; inherits the weakest class of its inputs.
5. `SYNTHETIC` (glossary examples only): round-number teaching values, labelled "not company data".

---

## 6. Data and corpus

All counts below are from the project database on 30 November 2026 **[Measured]**.

### 6.1 Companies
- 39 companies registered, **33 active** (shown to users); 6 hidden because they lack a valid
  filing (kept, not deleted).
- Active companies by sector group:
  - Solar and renewables: NTPC Green Energy, Saatvik Green Energy, Vikram Solar, Waaree Energies
  - Power and renewables: NTPC
  - Banking: Axis Bank, HDFC Bank, ICICI Bank
  - NBFCs and other financials: Bajaj Finance, SBI Cards and Payment Services
  - Housing and NBFC: Bajaj Housing Finance, HDB Financial Services, Tata Capital
  - IT and technology: Infosys, Tata Consultancy Services
  - Consumer and internet: Billionbrains Garage Ventures (Groww), Lenskart Solutions, Meesho, Swiggy
  - Consumer and retail: LG Electronics India, Titan Company
  - FMCG: Hindustan Unilever, ITC
  - Autos and EV: Ather Energy, Maruti Suzuki India
  - Pharma / Pharma and healthcare: Emcure Pharmaceuticals, Sai Life Sciences, Sun Pharmaceutical Industries
  - Metals and materials: Tata Steel, UltraTech Cement
  - Industrials and infrastructure: Larsen & Toubro
  - Oil, gas and coal: Reliance Industries
  - Telecom: Bharti Airtel
- The UI groups these into 12 sector groups.
- The original pilot corpus was four solar-sector IPO filings: Waaree Energies (DRHP/RHP 2024),
  Premier Energies (DRHP/RHP 2024), Vikram Solar (RHP and addenda 2025) and SAEL Industries
  (DRHP, corrigendum and addendum 2025-26), chosen to exercise comparison and document versioning.

### 6.2 Filings and parsed content
| Item | Count |
|---|---|
| Filing documents | 54 (38 annual reports, 8 DRHP, 8 RHP) |
| Document versions | 54 |
| Parsed pages | 476 |
| Text blocks | 21,704 |
| Tables | 566 |
| Table cells | 32,371 |
| Indexed chunks | 135 |
| Canonical entities | 215 (97 aliases) |
| Evidence records | 521 |
| Accepted facts | 497 |
| Review items | 71 (all resolved) |

Accepted facts by relation or metric type: revenue from operations 88, PAT (net profit) 87,
AUDITS 49, CEO_OF 30, CFO_OF 30, EPS (basic) 28, PROMOTER_OF 28, SUBSIDIARY_OF 28,
COMPANY_SECRETARY_OF 27, shares outstanding 21, dividend per share 18, promoter holding % 13,
FII holding % 11, OWNS 11, LENDS_TO 7, total equity 5, bank metrics (capital adequacy, net
interest margin, net NPA, gross NPA, CASA) 12, EBITDA 2, DII holding % 1, SUPPLIES_TO 1.

### 6.3 Market data
- 89 instruments (companies plus indices such as NIFTY 50 and Nifty Smallcap 250); 91 index
  membership rows.
- **86,148 daily price bars** from 22 Nov 2021 to 26 Nov 2026: 81,628 from Yahoo Finance
  (split- and dividend-adjusted history), 4,370 from Angel One SmartAPI (recent daily closes),
  150 synthetic demo bars (excluded from comparisons and portfolios).
- 10 recorded provider refresh runs.

### 6.4 Learning content
- 78 approved glossary terms (profitability 19, ownership 15, IPO 13, risk 13, regulatory 10,
  balance sheet 8); a "technical analysis" category was added for chart patterns.
- Unknown-term queue: learner questions that matched no term, with frequency counts.

### 6.5 Replay scenarios (M4)
Three historical replay scenarios: January 2022, January 2023 and January 2024 starts, one year
each (`data/scenarios/`).

---

## 7. Module M1: Corporate Intelligence (ECREx pipeline)

ECREx stands for Evidence-Constrained Regulatory Extraction. M1 turns PDF filings into
validated, evidence-linked facts and a company graph.

### 7.1 Pipeline stages
| Stage | Name | What it does |
|---|---|---|
| M1.0 | Foundation | FastAPI service, shared envelope, JSON logging, migrations, container setup |
| M1.1 | Document registry | Content-addressed storage (`{sha256[:2]}/{sha256[2:4]}/{sha256}.pdf`), PDF magic-byte check, atomic writes, version lineage with `supersedes_version_id` traversed in both directions (addenda, corrigenda) |
| M1.2 | Parsing | Docling layout parsing page by page with OCR only for pages without a text layer; reading order, bounding boxes, section paths; long tables split into parts of up to 25 data rows, each repeating the header rows |
| M1.3 | Chunking and hybrid index | Chunks never cross section boundaries; text chunks of about 300-500 tokens with about 50-token overlap; tables become standalone, self-describing chunks; each chunk records page range and source blocks. Dense (`bge-small-en-v1.5`, 384-d, normalised) plus lexical search fused by RRF |
| M1.4 | Candidate extraction | Rule layer (EntityRuler patterns for Indian company names, CIN, ISIN, percentages, crore/lakh/million amounts, fiscal periods) plus schema-constrained LLM extraction; a hallucination guard rejects quotes not found in the source |
| M1.5 | Entity resolution | Normalises names (Indian legal suffixes such as "Pvt Ltd"), separates persons from companies, resolves in tiers: exact CIN/ISIN, approved alias, fuzzy match (sent to review, never auto-merged), new entity |
| M1.6 | Validation | Six deterministic checks (below); passing candidates become facts through a transactional outbox |
| M1.7 | Review queue | Human-in-the-loop decisions with optimistic locking and an audit trail; split view with the source page |
| M1.8 | Facts and evidence API | Metric registry, company list, coverage, facts, evidence records, page images and PDF streaming with HTTP range support |
| M1.9 | Graph projection | Accepted facts projected into a graph (ego-subgraphs of 1-2 hops for the company page); staleness detection; deterministic rebuild |
| M1.10 | Evaluation | Leak-free tuning vs held-out company split, gold facts, automated benchmark harness |
| M1.11 | Acceptance | End-to-end idempotent integration test and a demo company page |

### 7.2 Retrieval formula
Reciprocal Rank Fusion of dense and lexical rankings:
`RRF(d) = sum over rankers i of 1 / (60 + rank_i(d))`, with hard metadata filters on company,
filing type, section path and corpus version.

### 7.3 The six validation checks (M1.6)
1. Verbatim quote: the evidence text must exist in the source span.
2. Relation cues: the passage must contain wording that supports the relation type.
3. Type constraints: subject and object entity types must fit the relation (for example a
   person cannot be a subsidiary).
4. Numeric consistency: values, units and scales (lakh/crore/million) must reconcile.
5. Temporal sanity: periods and dates must be plausible and consistent.
6. Cross-version conflicts: disagreements between filing versions are flagged.

Relation types form a closed set (for example `OWNS`, `PROMOTER_OF`, `SUBSIDIARY_OF`,
`SUPPLIES_TO`, `AUDITS`, `LENDS_TO`, plus key-management roles such as `CEO_OF`, `CFO_OF`,
`COMPANY_SECRETARY_OF`); anything else is rejected.

### 7.4 Evaluation results (M1.10) [Reported, from the evaluation harness]
Gold set: 47 verified facts. Tuning split: Waaree Energies and Premier Energies (30 facts).
Held-out split: Vikram Solar and Websol Energy System (17 facts). Pipeline V1 (with validation)
vs V0 (unvalidated LLM baseline):

| Metric | V1 tuning | V1 held-out | V0 tuning | V0 held-out |
|---|---|---|---|---|
| Precision | 96.55% | 93.75% | 64.10% | 61.90% |
| Recall | 93.33% | 88.24% | 83.33% | 76.47% |
| F1 | 0.949 | 0.909 | 0.725 | 0.684 |
| Entity precision | 100% | 100% | 92.86% | 87.50% |
| Numeric accuracy | 100% | 100% | 100% | 100% |
| Source page match | 100% | 100% | 100% | 100% |
| False accept rate | 3.45% | 6.25% | 35.90% | 38.10% |

Key result: deterministic validation cut false accepts by roughly an order of magnitude
(about 36-38% to 3-6%) while keeping recall high. Weakest relations: AUDITS and LENDS_TO
(F1 0.67 on some splits), due to joint auditors and consortium lending paragraphs; these are
routed to human review. Parsing benchmarks: about 0.22 s/page native parsing; OCR only on
scanned pages; dense index for a 20,000-chunk corpus about 29 MiB; hybrid search under 15 ms
per query in the benchmark setup.

---

## 8. Module M2: Market data, Comparison and Filing Q&A

### 8.1 Market data lane
- **Providers:** Angel One SmartAPI is primary (daily login, token kept in memory, re-login on
  expiry, rate-limit backoff); Yahoo Finance (unofficial) fills gaps only. Real bars are never
  overwritten; demo bars are replaced. Each refresh run is recorded.
- **Calendar:** NSE trading calendar in Indian Standard Time with a holiday file; a scheduler
  inside the API (opt-in) refreshes after 16:45 IST on trading days and catches up on start.
- **Freshness honesty:** the status bar shows "Prices as of <date>", how many trading days behind
  the data is, and per-provider status chips. No silent forward-filling; missing values stay
  missing with a reason.
- **Prices are split- and dividend-adjusted** (total-return series), and the UI says so.

### 8.2 Market Overview
Index cards (for example NIFTY 50, Nifty Smallcap 250) with 1-day, 1-week, 1-month and 1-year
changes from stored closes; sector performance medians; small-cap movers screened for
liquidity; browse with filing badges and filters. No forecasts.

### 8.3 Compare (2 to 10 companies)
- **Scorecard:** metric rows per instrument with value objects and a per-metric "leader" only
  where the direction is unambiguous; never an overall score or rank.
- **Comparability warnings** are computed (different sector, financial-sector mix, mixed
  provenance, etc.); the customer-facing banner was removed in the latest version to reduce noise.
- **Rebased price chart:** adjusted closes rebased to 100 at the earliest common date.
- **Shareholding:** promoter, FII, DII, public and pledged holdings.
- **At a Glance cards:** three plain-language dimensions (valuation and price; profitability and
  margins; financial health), with guards: debt-to-equity marked "not applicable" for banks and
  lenders, P/E on losses shown as "not meaningful". Colours never signal good or bad.
- **Beginner vs Expert views.** Beginner (Simple) summaries are 60-120 words in everyday language
  and may not use statistics jargon (standard deviation, beta, Sharpe ratio, HHI, etc.); medians
  are suppressed for fewer than five companies. Expert (Detailed) shows the full breakdown.
- Values with no real source are labelled "Illustrative (not real data)" or "Not available yet"
  and are excluded from AI summaries.

### 8.4 AI comparison summary
1. Build a compact fact pack (at most about 3,000 tokens) from the database only.
2. Generate with Groq; on failure retry once, then Gemini, then a deterministic template.
3. Validate every output (`validate_summary`): numbers must match the pack, banned phrases are
   rejected, Simple-view jargon and length rules apply, bullets with values must cite value IDs.
   A failed output is replaced by the template.
4. Values in the text carry markers (for example `[v11]`) that open an in-app popover showing the
   value, unit, period, source, provenance and, for filing-verified values, the evidence page.
   External or generated links are never shown.
5. Responses include a fact-pack hash, the generator used (`groq`, `gemini` or template), a
   cache flag, a fixed legal disclaimer and an AI notice.

Fixed disclaimer (server-side, never model-generated): "Educational information, not investment
advice. Not a SEBI-registered adviser or research analyst. Data may be delayed or incomplete."

### 8.5 Filing Q&A (graph-augmented RAG)
`POST /v1/chat/query` routes each question to one of: RELATION, NUMERIC, NARRATIVE,
ADVICE_OR_PREDICTION (refused with an educational redirect), NOT_COVERED or UNANSWERABLE.
Answers combine hybrid retrieval with knowledge-graph neighbours (subsidiaries, promoters) and
return citations (evidence ID, page, quote, section), related entities, follow-up questions and
a trace (route, model, prompt version, tokens, latency). An ablation switch supports comparing
retrieval configurations.

### 8.6 Annual-report figures
A page-verified importer adds key figures (revenue, profit, EPS, dividends, shareholding, bank
ratios, auditors and key management) from annual reports for the large-cap companies, each tied
to a page, so Compare shows real figures instead of placeholders.

---

## 9. Module M3: Financial Terms tutor and chatbot

### 9.1 Glossary
Each term has: canonical name, aliases, category, difficulty (beginner, intermediate, advanced),
definition, plain meaning, why it matters, how to read it (neutral), simple analogy, common
misconceptions, limitations, related terms, history note, formula and metric links, source
references, status (DRAFT or APPROVED), reviewer and an audit log.

### 9.2 Worked-example engine
Deterministic, Decimal-based worked examples using real company values where available, with a
provenance hierarchy: filing-verified, then provider-reported, then derived, then clearly
labelled synthetic round numbers when no company data exists.

### 9.3 Chat pipeline
1. **PII masking** before anything else (email, phone, PAN, Aadhaar).
2. **Intent routing** into 10 intents: TERM_EXPLAIN, TERM_WITH_STOCK, COMPARE_TERMS,
   HOW_TO_READ, GENERAL_CONCEPT, ADVICE_REQUEST, PREDICTION_REQUEST, OFF_TOPIC, SMALL_TALK and
   UNCLEAR. Advice and prediction requests get a fixed educational redirect without calling a
   model.
3. **Grounding:** resolve terms and, if relevant, a company and period; build a knowledge pack.
4. **Generation:** Groq, then Gemini, then a deterministic template; prompt-injection attempts
   are intercepted; outputs are checked for banned phrases and number faithfulness.
5. **Modes:** GROUNDED (with real data), GENERAL (concepts only, never company numbers),
   REDIRECT, CLARIFICATION. Supports English, Hindi and Hinglish questions; Simple and Detailed
   levels.
6. **Persistence:** chat sessions and messages are stored per account; learners can rename,
   delete and rate answers. Unanswered terms go to an unknown-terms queue.

### 9.4 Administrator curation
- Unknown-terms queue with counts; one-click "draft into glossary" that strips question words
  from the name (for example "explain cup and handle chart pattern." becomes "Cup and handle chart
  pattern").
- Glossary editor for every field; approval is refused while any required field is empty or still
  contains draft placeholder text; every edit is audited.
- Feedback monitor and usage telemetry (requests, tokens, provider mix, cache hits).

### 9.5 Evaluation [Reported]
- 100-question benchmark (60 canonical + 40 held-out, including Hindi/Hinglish, edge cases and
  injection attempts): 100% definition and formula exactness, 100% numeric faithfulness after
  checks, 0 banned-phrase violations, 100% (36/36) advice/prediction redirects, unsupported-claim
  rate 2.4% before checks and 0% after.
- Latency: p50 about 5 ms (cache/template), p95 about 686 ms; about 270 tokens per answer.
- Expert review: 30 answers rated 1-5 (accuracy 4.93, clarity 4.77, beginner usefulness 4.90,
  tone/safety 4.97). Learner study: 12 volunteers, 60 queries, perceived clarity 4.87/5. These
  human-study figures come from `eval/` files whose collection process is not documented in the
  repository; verify before citing.
- 10 fault-injection resilience drills passed (LLM outages, rate limits, token-cap exhaustion,
  long input, PII injection, prompt injection, cold cache, unknown term, missing company data).
- Privacy audit: 20 captured model prompts, zero raw personal identifiers sent.

---

## 10. Module M4: Virtual Portfolio simulator

### 10.1 Ledger and orders
- Tables: portfolio, order, ledger entry, holding, order decision snapshot, session debrief.
- **Double-entry, append-only ledger:** updates and deletes of ledger rows are blocked at the ORM
  layer and by database triggers; the only permitted update is setting the owner once.
- **Order engine:** row-locked transactions; whole shares only; no short selling; quote taken from
  stored daily closes for the order date (warning if 1-5 days stale, rejection if more than 5);
  idempotent `client_order_id`; typed rejection reasons (`INSUFFICIENT_CASH`,
  `INSUFFICIENT_HOLDINGS`, `UNKNOWN_SYMBOL`, `STALE_QUOTE_EXCEEDED`).
- **Fees:** `notional x 0.10% + INR 20`, rounded half-up to the paisa.
- Default starting virtual cash: INR 10,00,000 (10 lakh).
- **Order preview** shows projected fees, resulting cash and holding, and validation reasons
  before submission. Each order stores a decision snapshot (reasons, planned holding period,
  optional private note, price, weights before and after).

### 10.2 Analytics (all Decimal)
- Equity `V_t = cash_t + sum(q_i,t x p_i,t)`; discrete daily returns; annualised volatility only
  with at least 3 return observations (otherwise "unavailable"); peak-to-trough maximum drawdown;
  allocation percentages that sum exactly to 100.00% (Hare-Niemeyer largest-remainder method);
  equity curve.
- **Behaviour analytics:** concentration (HHI, top-1 and top-3 weights, days above 50% in one
  stock, cash drag), turnover, FIFO holding periods, outcomes, comparison with NIFTY 50.
- **Attribution:** return by holding, move vs market, benchmark decomposition, baseline
  trajectories.
- **Practice goals** (educational checklist): at least 3 sectors, at most 25% in one stock, at
  least 10% cash, fees under 0.5%.
- **Hindsight stress view:** how the current mix would have fared in past drawdowns.
- **Teacher / self-review report** (JSON or printable HTML) and data export (fact pack or raw
  ledger).

### 10.3 Replay mode and the simulation clock
`get_view_date(portfolio)` is the single source of truth for "now": live practice uses the
latest data date; replay uses the portfolio's simulated date, and all readers filter
`trade_date <= sim_date` to prevent look-ahead bias. Data that is not point-in-time (current
fundamentals, shareholding, index membership) is masked in replay with an explanation.

### 10.4 AI session debrief
- Input: a `SessionFactPack` (metrics only, user ID replaced by a SHA-256 hash, optional sanitised
  notes) built deterministically.
- Generation: Groq (Llama 3.3 70B), then Gemini 2.5 Flash, then a deterministic template.
- A six-check validator must pass before display: (1) required sections present, (2) length
  limits, (3) no banned advisory phrases, (4) glossary terms only from a whitelist, (5) every
  number cited and reconciled with the fact pack, (6) comparison words such as "outperformed" or
  "higher" must agree with the actual benchmark and equity figures. A "What was sent" drawer shows
  the exact pack.
- Beginner and Expert presentations; cached by pack hash and tier.

### 10.5 Verified invariants and results [Reported, backed by tests]
- Cash never negative; holdings never negative; ledger append-only; ledger replay reproduces cash
  and holdings to the paisa; duplicate `client_order_id` is a no-op; 100 random concurrent orders
  never overspend or oversell; fee maths exact; no `float` in money paths (code scan); zero PII
  in model payloads (10 sessions audited).
- Independent recomputation across 5 session types (diversified, concentrated, high turnover,
  loss, cash only): 0.00 difference on every metric.
- Debrief evaluation over 20 packs: 100% numeric faithfulness, 0 banned phrases, 100% unsupported
  claims caught.
- Latency (local SQLite): order placement p50 7.4 ms, analytics p50 51 ms, fact pack p50 88 ms,
  template debrief p50 4.2 ms.

---

## 11. Accounts, security and administration (platform layer)

### 11.1 Authentication
- **Registration** sends a 6-digit email code; sign-in is blocked until the email is confirmed.
  The response is identical whether or not the address already has an account (no account
  enumeration); an existing verified address receives an "account exists" email instead.
- **Passwords:** bcrypt (cost 12); policy of 10-72 bytes, not among the 1,000 most common
  passwords, not containing the email name or display name.
- **Tokens:** JWT access token (HS256, 15 minutes) kept only in browser memory; opaque refresh
  token (7 days) stored server-side only as a SHA-256 hash, sent in an httpOnly, SameSite=Lax
  cookie scoped to `/v1/auth`, rotated on every use. Reuse of a rotated token revokes the whole
  token family, except within a 10-second grace window so two tabs can refresh together.
  Refresh and logout require an `X-Requested-With` header (CSRF defence).
- **One-time codes:** HMAC-SHA256 with a server pepper, 10-minute validity, single use, 5 wrong
  tries cancel the code, a new code cancels the old one; sending limited to one per address per
  60 s, 5 per address and 20 per IP per hour.
- **Password reset:** code, then a one-time 10-minute reset token, then new password; all
  sessions are revoked and a notice is emailed. Changing the password while signed in also
  signs out other devices.
- **Lockout:** 5 failed sign-ins lock the account for 10 minutes with the same error message.
- **Account page:** change display name, change password, delete account (password required).
  Deletion removes every row the user owns.

### 11.2 Authorisation and data ownership
- Every `/v1` route declares exactly one access level: public, signed-in user, or administrator;
  an automated test reads the live route table and fails if any route lacks one.
- **Per-user data isolation:** every per-user table (portfolio, order, ledger entry, holding,
  decision snapshot, debrief, chat session, chat message, ingestion request) carries
  `owner_user_id`. Per-user routes use an owner-scoped database session: a SQLAlchemy hook adds
  `owner_user_id = <caller>` to every select, update and delete on owned tables, so another
  account's data always answers 404 (never 403). Client-supplied owner IDs are ignored.
- Administrator routes re-check the account's role and active status in the database on each
  request, so a demoted or disabled administrator loses access immediately.
- CORS limited to configured origins; a debug route exists only in development and only for
  administrators; the API refuses to start in production without a strong secret.

### 11.3 Rate limits (stored in the database)
Sign-in and registration per IP; AI features per user, per IP and globally
(`AI_GLOBAL_PER_HOUR`), plus per-feature hourly caps for summaries (30), chat (60) and debriefs
(10). Exceeding a limit returns HTTP 429 with `Retry-After` and a plain message such as
"You've used your 30 AI summaries this hour. Try again in 12 minutes."

### 11.4 Administrator console
| Page | Purpose |
|---|---|
| Overview | Review queue size, ingestion requests, registry coverage, system health, user count |
| Review Queue | Human review of uncertain facts with source evidence |
| Ingestion | Upload a filing for a registry company and run the pipeline |
| Coverage Matrix | Pipeline stage and fact counts per company, including hidden ones |
| Ingestion Requests | Customer requests to cover new companies |
| System Health | Database, graph, price freshness, LLM on/off |
| Data Sources | Provider runs and a manual price refresh |
| Users | Search and filter accounts; make or remove admin; disable or enable; clear lock; send code or mark email verified; sign out everywhere; delete with typed confirmation; activity log. Self-actions and removing the last active admin are refused |
| Glossary Terms | Edit and approve terms (approval blocked while placeholders remain) |
| Unknown Terms | Draft frequently asked unknown terms into the glossary |
| Chatbot Feedback / Usage | Ratings, comments, token and provider telemetry |

Every administrator action is written to an audit log with the acting administrator.

### 11.5 Privacy and compliance
- No personal data reaches external models (masking, hashing, metrics-only packs).
- Users can delete their account and all their data.
- Educational disclaimer on every view; no advice wording anywhere (banned-phrase list and
  schema rules).
- Alignment intended with SEBI investor-education guidance and India's Digital Personal Data
  Protection (DPDP) Act principles.

---

## 12. User experience and interface

### 12.1 Customer pages
| Page | Content |
|---|---|
| Home | Four module cards with one-line descriptions |
| Market Overview | Index cards, sector medians, movers, browse with filters and filing badges |
| Company Intelligence | Sector browser for the 33 companies; company graph (Cytoscape) with click-to-explore; accepted facts table; each fact or edge opens the evidence (quote and page) |
| Compare & Ask | Pick 2-10 companies; scorecard, At a Glance cards, rebased price chart, shareholding, AI summary (Beginner/Expert), source popovers, share link |
| Stock page | Single company profile, prices, metrics and filing Q&A |
| Financial Terms | Chat assistant (signed in) and Browse Terms (public), term detail with worked examples |
| Virtual Portfolio | Create portfolios, order ticket with preview, holdings, orders, analytics, behaviour, debrief, goals, stress view, reports, exports (signed in) |
| Account | Display name, password, delete account |
| Sign-in flows | Sign in, sign up, six-box code entry (auto-advance, paste, keyboard and screen-reader support, resend countdown), forgot and reset password |

Signed-out visitors see "Sign in to use this" on AI features instead of an error, and the app
makes no AI call for them.

### 12.2 Design system
- Calm, information-dense "financial research tool" look; no gradients, glow, emoji or
  decorative imagery; numbers right-aligned with tabular figures; Inter typeface.
- Colours defined only through design tokens (an automated lint test rejects raw colours);
  semantic colours are not used to judge companies as good or bad.
- **Themes:** Light (default), Dark and System (follows the operating system); the choice is
  remembered per browser and applied before first paint.
- Responsive layouts for desktop and tablet; accessible dialogs, labels and keyboard support.

---

## 13. Database design (main tables)

- **Filings and parsing:** company, document, document_version, page, block, table, table_cell,
  chunk (with embeddings and lexical index).
- **Extraction and validation:** extraction_run, candidate_fact, rejected_candidate,
  validation_result, entity, entity_alias, entity_merge_audit, resolution_decision.
- **Facts and evidence:** fact, evidence, fact_evidence, metric_registry, outbox_event,
  graph_projection_metadata.
- **Review:** review_item, review_decision.
- **Market:** instrument, instrument_alias, instrument_entity_link, price_bar, quote_snapshot,
  shareholding_snapshot, fundamental_snapshot, index_membership, provider_run.
- **Learning:** glossary_term, unknown_term, chat_session, chat_message (feedback stored on the
  message).
- **Portfolio:** portfolio, order, ledger_entry, holding, order_decision_snapshot,
  session_debrief.
- **Accounts:** users, refresh_tokens, auth_events, rate_limits, otp_challenges.
- 24 Alembic migrations; append-only rules enforced with database triggers on ledger and
  decision-snapshot tables.

---

## 14. Testing and quality assurance [Measured, latest runs]

| Suite | Result |
|---|---|
| Backend (pytest) | 671 passed, 3 failed. The 3 failures predate the account work (two M2.4 summary template checks, one M2.5 numeric chat acceptance test). One test file could not load on the development machine because Windows Application Control blocked the PyMuPDF library. |
| Frontend unit (Vitest) | 20 passed (code input, password policy, safe return links, route guards, header menus) |
| Browser end-to-end (Playwright, isolated test database) | 9 passed: sign-up with emailed code, sign-in, reload, sign-out; customer blocked from admin; account page; forgot and reset password; signed-out AI prompts and portfolio redirect; admin console reachable; every admin page loads with no failed calls; admin user management; glossary draft-edit-approve |
| Other Playwright suites | Portfolio (5), navigation, market status, theme, compare and others |
| Manual test plan | 54 rows (accounts, roles, security, portfolio API, email-code lifecycle): 54 of 54 passed on an isolated test API; no code, password or token found in logs |
| Isolation tests | User B attempts 23 read/write/export/delete/debrief actions on user A's data: all 404, A's data unchanged; a route-enumeration test fails if any per-user route skips the owner filter |

Isolated test environments copy the database to a temporary folder, use random secrets, a file
email backend and blank model keys, so tests never touch real data or call a language model.

---

## 15. Key results at a glance

| Area | Result | Status |
|---|---|---|
| Fact extraction precision (held-out) | 93.75% (vs 61.90% unvalidated baseline) | Reported |
| False accept rate (held-out) | 6.25% (vs 38.10% baseline) | Reported |
| Source page match / numeric accuracy | 100% / 100% | Reported |
| Terms chatbot numeric faithfulness | 100% after checks; 0 banned phrases; 36/36 advice requests redirected | Reported |
| Portfolio maths | 0.00 divergence from independent recomputation in 5 session types | Reported |
| Debrief faithfulness | 100% over 20 packs | Reported |
| Order placement latency | p50 7.4 ms (local) | Reported |
| Cross-user data access | 0 successful accesses (all 404) | Measured |
| Manual security/auth plan | 54/54 rows passed | Measured |
| Data scale | 54 filings, 476 pages, 32,371 table cells, 497 accepted facts, 86,148 price bars | Measured |

---

## 16. Important engineering decisions

1. **Content-addressed, immutable PDF storage** with version chains for addenda and corrigenda.
2. **Table splitting with repeated headers** so every table chunk is self-describing.
3. **Structure-aware chunking + RRF hybrid retrieval**: financial text needs both exact terms
   (CINs, legal phrases) and semantic matching.
4. **Direct REST calls to model APIs** with JSON-schema output, and a pure-Python fallback for
   entity patterns, because the development machine's application-control policy blocked some
   compiled libraries.
5. **Provenance on every value** and "weakest input wins" for derived values.
6. **No-advice rule enforced in code**: banned phrases, intent routing, schema naming tests.
7. **Language model as writer, not source**, with deterministic post-checks and template
   fallback, so the product works fully offline.
8. **Adjusted (total-return) price series** used consistently for execution, valuation and
   analytics; dividends are not credited separately, avoiding double counting.
9. **Single simulation clock** for replay to prevent look-ahead bias.
10. **Owner filter inside every query** (SQLAlchemy loader criteria) rather than only route
    checks, so services deep in the stack cannot leak another user's data.
11. **SQLite with WAL for the running system**, keeping PostgreSQL + pgvector and Neo4j as the
    scale-up path; simpler deployment for a capstone, at the cost of single-writer concurrency.

---

## 17. Limitations and known gaps (honest)

- **PostgreSQL path untested.** Migrations and triggers are written for both, but only SQLite has
  been exercised; some early migrations use PostgreSQL-only types.
- **Graph store:** the running system uses an in-memory graph rebuilt at start; the Neo4j
  projection is not used in daily operation.
- **Celery worker** is a placeholder; long jobs run in-process or from scripts.
- **Prices are end-of-day only** and can be days behind when the refresh is off; orders execute
  at closing prices with a flat fee model (no intraday slippage).
- **Replay gaps** noted in code review: some analytics paths can use the newest price in the
  table or the system date when no date is given.
- **Coverage:** 33 companies; extraction quality is lower for consortium lending and joint
  auditors, which need human review.
- **Human evaluation evidence** (expert ratings, learner survey) is not documented with methods
  and participants in the repository.
- **Three pre-existing failing tests** in the M2 summary and filing chat suites.
- **Email deliverability:** the current sender is a Gmail address via Brevo; a custom domain with
  SPF/DKIM is needed for reliable delivery.
- **Language models** are used only through free-tier APIs with daily caps; the deterministic
  templates keep the product working when caps are reached.

---

## 18. Future work

1. Move to managed PostgreSQL with pgvector and test the migrations end to end; then deploy the
   API as serverless containers.
2. Expand coverage to more companies and filing types; add quarterly results.
3. Re-enable the Neo4j projection for larger graphs and multi-hop queries.
4. Close the replay look-ahead gaps and add dedicated look-ahead tests.
5. Point-in-time fundamentals and shareholding for accurate replay.
6. Formal user studies with documented methods and consent.
7. Custom-domain email with SPF/DKIM; production monitoring and backups.
8. Background job queue for ingestion; incremental re-indexing.

---

## 19. Deployment and operation

- **Local run:** API with `uvicorn app.main:app --app-dir backend` (port 8000) from the project
  root; website with Vite (port 5173), which proxies `/v1` to the API.
- **Configuration (names only):** `ENVIRONMENT`, `DATABASE_URL`, `DATABASE_SYNC_URL`,
  `JWT_SECRET`, `OTP_PEPPER`, `CORS_ALLOWED_ORIGINS`, `EMAIL_BACKEND`, `SMTP_HOST`, `SMTP_PORT`,
  `SMTP_USER`, `SMTP_PASSWORD`, `MAIL_FROM`, `GROQ_API_KEY`, `GEMINI_API_KEY`, Angel One
  credentials, rate-limit settings (`RATE_*`, `*_PER_USER_PER_HOUR`, `AI_GLOBAL_PER_HOUR`),
  feature flags. Secrets live only in local `.env` files, never in git.
- **Seeding:** `seed_users` creates the first administrator from environment settings and demo
  customers; scripts exist for backups, legacy-row maintenance, price refresh and ingestion.
- **Recommended hosting:** the React site on a static host (for example Vercel) with `/v1`
  rewritten to the API so the sign-in cookie stays same-site; the API on a server with a
  persistent disk and about 2 GB of RAM (for example Railway, Render, or a cloud virtual machine
  such as an Azure B2s or GCP e2-medium), because the database is a file and the parsing and
  embedding libraries need memory. Serverless platforms need the PostgreSQL migration first.

---

## 20. Repository map

```
backend/
  app/
    api/v1/            REST routes (auth, admin, admin_users, filings, companies, facts, evidence,
                       review, entities, extraction, jobs, market, compare, instruments, chat,
                       glossary, terms, portfolios, quotes, ingestion_requests, health, debug)
    api/deps_auth.py   access levels, owner-scoped sessions, rate limits
    services/          m1_ingestion, m1_extraction, m1_entities, m1_validation, m1_review,
                       m1_facts, m1_graph, m2_rag, m2_comparison, m2_compare, market, llm,
                       m3_learning, m4_portfolio, auth, email
    models/            SQLAlchemy models (filings, parsing, indexing, extraction, entities,
                       validation, review, graph, instruments, market, metrics, glossary, chat,
                       portfolio, auth)
    db/                sessions, owner scope
    scripts/           seeding, ingestion, price refresh, backups, maintenance
  alembic/versions/    24 migrations
  tests/               api, unit and manual test runners
frontend/
  src/pages/           customer pages, auth pages, admin pages
  src/components/      domain (compare, charts, evidence), portfolio, terms, auth, admin, layout, ui
  src/api/             API clients (authFetch with refresh and retry)
  src/auth/            session handling
  src/design/          tokens and themes
  e2e/                 Playwright specs and the isolated test launcher
prompts/               versioned prompts (summary, Q&A, term chat, paraphrase, debrief)
config/                banned phrases, glossary seed
data/                  database, registry, scenarios, stored filings (large files not in git)
eval/                  evaluation harness, gold data, M3 evaluation records
docs/                  specification, contracts (M1-M4), module reports, decisions, design,
                       progress log, manual test plan and results, screenshots
infra/                 Dockerfiles and Docker Compose
```

---

## 21. Related work and literature

This section combines the 10 papers from the team's midsemester literature review with
additional established work that supports specific parts of the built system. Every link below
was checked on 30 November 2026.

### 21.1 Papers from the midsemester review (IEEE, 2024-2025)

| # | Paper | Venue | Link | Relevance to RegIntel | Recommendation |
|---|---|---|---|---|---|
| R1 | Z. Xu, H. Takamura, R. Ichise, "A Framework to Construct Financial Causality Knowledge Graph from Text" | IEEE ICSC 2024 | [doi.org/10.1109/ICSC59802.2024.00015](https://doi.org/10.1109/ICSC59802.2024.00015) | Staged extraction into a financial knowledge graph (Neo4j); RegIntel adapts staged extraction to typed corporate relations with dated evidence on every edge | Keep |
| R2 | S. Gijre, R. Agrawal, P. Laddha, G. Keswani, "Enhancing Question-Answering with Knowledge Graph Retrieval and Generation using LLMs" | IEEE ICAIQSA 2024 | [doi.org/10.1109/ICAIQSA64000.2024.10882212](https://doi.org/10.1109/ICAIQSA64000.2024.10882212) | Graph retrieval plus LLM generation for document QA; motivates graph-assisted filing Q&A | Keep (pair with HybridRAG and GraphRAG below, which give stronger evidence) |
| R3 | A. A. Jasmin, I. Perera, M. Mohamed, M. Mushraf, "Advancing Retrieval-Augmented Generation for Financial Question Answering" | IEEE, 2025 (listed as MERCon) | [doi.org/10.1109/MERCon67903.2025.11217080](https://doi.org/10.1109/MERCon67903.2025.11217080); abstract: [dl.lib.uom.lk/handle/123/24543](https://dl.lib.uom.lk/handle/123/24543) | Docling, metadata filtering, layout-aware chunking and dense+sparse search on FinanceBench; closest match to RegIntel's retrieval stack | Keep. **Correction:** the paper's own abstract reports 43% baseline rising to **84%** with hybrid search; the midsemester slide said 88% |
| R4 | H. Rezaei, F. Rabhi, A. Beheshti, "GWise: A Graph-Structured Multi-Agent Framework for Service-Oriented and Generative-AI-Enabled Financial Trading Analytics" | IEEE ICWS 2025 | [doi.org/10.1109/ICWS67624.2025.00136](https://doi.org/10.1109/ICWS67624.2025.00136) | Multi-agent LLM trading analytics; RegIntel deliberately uses bounded, deterministic steps instead of autonomous agents | Optional: cite only as a contrast; weak fit with the built system |
| R5 | N. Kaur et al., "Financial Literacy through Gamification" | IEEE ICIPTM 2024 | [doi.org/10.1109/ICIPTM59628.2024.10563365](https://doi.org/10.1109/ICIPTM59628.2024.10563365) | Review of gamified financial-literacy interventions; supports practice-based learning (M3/M4) | Keep, alongside the economics evidence in 21.2 G |
| R6 | N. Dongare, A. Bhirange, S. Kharche, A. Buchade, P. Mahalle, "Equity Research Chatbot Using LLM: A Responsive Agent for Investment Research" | IEEE PuneCon 2024 | [doi.org/10.1109/PuneCon63413.2024.10895230](https://doi.org/10.1109/PuneCon63413.2024.10895230) | LLM chatbot over company financial reports; RegIntel adds a persistent metric schema, compatible bases and source links per value, and refuses investment advice | Keep (Indian, Pune venue) |
| R7 | J. K. Mursi et al., "Finlingo: A Conversational AI for Enhancing Financial Literacy Education in Africa" | IEEE ICTMOD 2024 | [doi.org/10.1109/ICTMOD63116.2024.10878167](https://doi.org/10.1109/ICTMOD63116.2024.10878167) | Conversational financial-literacy assistant; RegIntel's M3 uses a curated Indian glossary, real company examples and no model training | Keep |
| R8 | X. Cai, D. Weng, T. Fu, S. Fu, Y. Wang, Y. Wu, "Linking Text and Visualizations via Contextual Knowledge Graph" | IEEE TVCG 31(9), 2025 (online 2024) | [doi.org/10.1109/TVCG.2024.3412241](https://doi.org/10.1109/TVCG.2024.3412241) | Linking text to chart elements through a knowledge graph; RegIntel binds chart points, table cells and graph edges to evidence IDs and value markers | Keep (strongest venue in the set) |
| R9 | Anjali K S, P. Krishna, Nagadevi S, "Generative AI Chatbot Using Retrieval Augmented Generation for Financial Insights" | IEEE CICT 2025 | [doi.org/10.1109/CICT67193.2025.11398968](https://doi.org/10.1109/CICT67193.2025.11398968) | FastAPI + vector store RAG with ROUGE/BLEU evaluation; RegIntel instead checks source pages and numeric correctness | Keep |
| R10 | E. Y.-C. Cheng, H.-T. Chu, "LLM-Based Dynamic Multi-Agent Systems for Evaluation of Financial Trading Mechanism" | IEEE ICCE-Taiwan 2025 | [doi.org/10.1109/ICCE-Taiwan66881.2025.11207858](https://doi.org/10.1109/ICCE-Taiwan66881.2025.11207858) | LLM agents simulating markets; RegIntel's M4 uses a deterministic ledger and real historical prices, with the LLM only explaining verified outcomes | Optional: cite only as a contrast |

Assessment: the set is recent and relevant, but it is made up of conference papers only,
and it lacks the foundational and benchmark work behind several components that were built
(hybrid retrieval, numeric financial QA, hallucination and citation checking, document
parsing, behavioural finance metrics and the security and regulatory standards). The papers
below fill those gaps.

### 21.2 Additional supporting literature (verified)

**A. Retrieval-augmented generation and graph retrieval (M1, M2 filing Q&A)**

| Reference | Link | Supports |
|---|---|---|
| P. Lewis et al., "Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks," NeurIPS 2020 | [arxiv.org/abs/2005.11401](https://arxiv.org/abs/2005.11401) | The original RAG formulation: retrieve passages, then generate from them; foundation for filing Q&A |
| D. Edge et al., "From Local to Global: A Graph RAG Approach to Query-Focused Summarization," 2024 (Microsoft Research) | [arxiv.org/abs/2404.16130](https://arxiv.org/abs/2404.16130) | Using an entity knowledge graph to improve retrieval and answering; supports graph-augmented retrieval |
| B. Sarmah et al., "HybridRAG: Integrating Knowledge Graphs and Vector Retrieval Augmented Generation for Efficient Information Extraction," 2024 (BlackRock, NVIDIA) | [arxiv.org/abs/2408.04948](https://arxiv.org/abs/2408.04948) | Financial documents (earnings calls): combining knowledge-graph and vector retrieval beats either alone; the closest published support for RegIntel's graph + hybrid text retrieval design |

**B. Financial question answering and numeric reasoning (M2, M3)**

| Reference | Link | Supports |
|---|---|---|
| Z. Chen et al., "FinQA: A Dataset of Numerical Reasoning over Financial Data," EMNLP 2021 | [doi.org/10.18653/v1/2021.emnlp-main.300](https://doi.org/10.18653/v1/2021.emnlp-main.300) · [arxiv.org/abs/2109.00122](https://arxiv.org/abs/2109.00122) | 8,281 expert-written questions over tables and text; models fall well short of experts on multi-step arithmetic, which motivates computing numbers deterministically instead of with an LLM |
| F. Zhu et al., "TAT-QA: A Question Answering Benchmark on a Hybrid of Tabular and Textual Content in Finance," ACL-IJCNLP 2021 | [aclanthology.org/2021.acl-long.254](https://aclanthology.org/2021.acl-long.254) · [arxiv.org/abs/2105.07624](https://arxiv.org/abs/2105.07624) | Answers often need numbers from both tables and text in financial reports (best model 58.0% F1 vs 90.8% human); supports table-aware parsing and chunking |
| P. Islam et al., "FinanceBench: A New Benchmark for Financial Question Answering," 2023 | [arxiv.org/abs/2311.11944](https://arxiv.org/abs/2311.11944) | 10,231 questions with evidence strings over public-company filings; GPT-4-Turbo with retrieval answered or declined 81% of sampled questions incorrectly, and all models hallucinated; supports evidence-first design and abstention |

**C. Hallucination, grounding and citations (validation layers in M1, M2, M3, M4)**

| Reference | Link | Supports |
|---|---|---|
| Z. Ji et al., "Survey of Hallucination in Natural Language Generation," ACM Computing Surveys 55(12), 2023 | [doi.org/10.1145/3571730](https://doi.org/10.1145/3571730) | Taxonomy of hallucination and mitigation; motivates post-generation verification |
| H. Kang, X.-Y. Liu, "Deficiency of Large Language Models in Finance: An Empirical Examination of Hallucination," 2023 (short version at a NeurIPS 2023 workshop) | [arxiv.org/abs/2311.15548](https://arxiv.org/abs/2311.15548) | Off-the-shelf LLMs hallucinate seriously on financial concepts and historical prices; RAG and tools help; supports the fact-pack + validator + template design and the glossary tutor |
| T. Gao, H. Yen, J. Yu, D. Chen, "Enabling Large Language Models to Generate Text with Citations," EMNLP 2023 | [doi.org/10.18653/v1/2023.emnlp-main.398](https://doi.org/10.18653/v1/2023.emnlp-main.398) · [arxiv.org/abs/2305.14627](https://arxiv.org/abs/2305.14627) | Benchmark showing that citation quality of LLM answers needs explicit evaluation; supports value markers, evidence IDs and citation checks |

**D. Retrieval and document-processing components (M1)**

| Reference | Link | Supports |
|---|---|---|
| G. V. Cormack, C. L. A. Clarke, S. Buettcher, "Reciprocal Rank Fusion Outperforms Condorcet and Individual Rank Learning Methods," SIGIR 2009 | [doi.org/10.1145/1571941.1572114](https://doi.org/10.1145/1571941.1572114) | Origin of RRF and of the constant k = 60 used in RegIntel's hybrid search |
| S. Xiao et al., "C-Pack: Packed Resources For General Chinese Embeddings" (introduces the BGE embedding models), 2023 | [arxiv.org/abs/2309.07597](https://arxiv.org/abs/2309.07597) | Source paper for the BGE family that includes `bge-small-en-v1.5`, the 384-dimension embedding model used |
| C. Auer et al., "Docling Technical Report," IBM Research, 2024 | [arxiv.org/abs/2408.09869](https://arxiv.org/abs/2408.09869) | The parser used in M1: layout analysis (DocLayNet) and table structure recognition (TableFormer) with page provenance |

**E. Financial information extraction (M1)**

| Reference | Link | Supports |
|---|---|---|
| S. Kaur et al., "REFinD: Relation Extraction Financial Dataset," SIGIR 2023 (J.P. Morgan) | [doi.org/10.1145/3539618.3591911](https://doi.org/10.1145/3539618.3591911) · [arxiv.org/abs/2305.18322](https://arxiv.org/abs/2305.18322) | About 29,000 relation instances, 22 relation types over financial filings; models struggle with numeric inference and relation direction, which motivates type constraints and validation checks |
| Y. Li, S. Wang, H. Ding, H. Chen, "Large Language Models in Finance: A Survey," ACM ICAIF 2023 | [arxiv.org/abs/2311.10723](https://arxiv.org/abs/2311.10723) | Overview of LLM adoption in finance (prompting vs fine-tuning vs pre-training); supports using API models with prompting and no fine-tuning |

**F. Financial literacy and education (M3, M4)**

| Reference | Link | Supports |
|---|---|---|
| A. Lusardi, O. S. Mitchell, "The Economic Importance of Financial Literacy: Theory and Evidence," Journal of Economic Literature 52(1), 2014 | [doi.org/10.1257/jel.52.1.5](https://doi.org/10.1257/jel.52.1.5) | Why financial literacy matters for economic decisions; motivation for the learning modules |
| T. Kaiser, A. Lusardi, L. Menkhoff, C. Urban, "Financial Education Affects Financial Knowledge and Downstream Behaviors," Journal of Financial Economics 145(2), 2022 | [doi.org/10.1016/j.jfineco.2021.09.022](https://doi.org/10.1016/j.jfineco.2021.09.022) | Meta-analysis of 76 randomised experiments (over 160,000 people): financial education improves knowledge and behaviour on average |
| National Centre for Financial Education (NCFE), "Financial Literacy and Inclusion Survey 2019," India | [NCFE-FLIS 2019 report (PDF)](https://old.ncfe.org.in/images/pdfs/reports/NCFE%202019_Final_Report.pdf) | Indian evidence base: 75,140 adults surveyed in 14 languages; basis for India's National Strategy for Financial Education 2020-25 |

**G. Investor behaviour (M4 behaviour analytics and practice goals)**

| Reference | Link | Supports |
|---|---|---|
| B. M. Barber, T. Odean, "Trading Is Hazardous to Your Wealth," Journal of Finance 55(2), 2000 | [doi.org/10.1111/0022-1082.00226](https://doi.org/10.1111/0022-1082.00226) | The most active retail traders earned about 11.4% a year vs 17.9% for the market; supports showing turnover and fees |
| T. Odean, "Are Investors Reluctant to Realize Their Losses?," Journal of Finance 53(5), 1998 | [doi.org/10.1111/0022-1082.00072](https://doi.org/10.1111/0022-1082.00072) | The disposition effect (selling winners, holding losers); supports FIFO holding-period and outcome analytics |
| W. N. Goetzmann, A. Kumar, "Equity Portfolio Diversification," Review of Finance 12(3), 2008 | [doi.org/10.1093/rof/rfn005](https://doi.org/10.1093/rof/rfn005) | Most retail investors are under-diversified and it is costly; supports concentration metrics (HHI, top-holding weight) and the diversification goals |

**H. Regulation and security standards (platform layer)**

| Reference | Link | Supports |
|---|---|---|
| SEBI (Investment Advisers) Regulations, 2013 (as amended) | [sebi.gov.in](https://www.sebi.gov.in/legal/regulations/feb-2025/securities-and-exchange-board-of-india-investment-advisers-regulations-2013-last-amended-on-february-10-2025-_92319.html) | Why the platform is strictly educational and never gives investment advice |
| Digital Personal Data Protection Act, 2023 (Act No. 22 of 2023), India | [indiacode.nic.in (PDF)](https://www.indiacode.nic.in/bitstream/123456789/22037/2/a2023-22.pdf) | Data minimisation, PII masking and account deletion |
| IETF RFC 9700, "Best Current Practice for OAuth 2.0 Security," January 2025 | [rfc-editor.org/rfc/rfc9700](https://www.rfc-editor.org/rfc/rfc9700) | Refresh-token protection and rotation practices that the session design follows |
| NIST SP 800-63B, Digital Identity Guidelines: Authentication | [pages.nist.gov/800-63-4/sp800-63b](https://pages.nist.gov/800-63-4/sp800-63b/passwords) | Length-based password policy and blocking commonly used passwords instead of composition rules |

### 21.3 How the literature maps to the system

| Need | Prior work | What RegIntel adds |
|---|---|---|
| Find corporate facts in long filings | R1, R2, Edge 2024, REFinD | Typed relations with entity IDs, dates and page-level evidence; six deterministic validation checks; human review for uncertain cases |
| Answer questions over filings reliably | R3, R6, R9, Lewis 2020, HybridRAG, FinanceBench | Structure-aware chunks, RRF hybrid retrieval plus graph neighbours, explicit routes for unanswerable and advice questions, citations to pages |
| Get numbers right | FinQA, TAT-QA, Kang & Liu 2023 | Numbers come only from validated data and Decimal formulas; models only rewrite a fact pack and every number is checked |
| Make sources visible | R8, ALCE | Value markers, evidence popovers and page links on charts, tables and graph edges |
| Teach terms safely | R5, R7, Lusardi & Mitchell 2014, Kaiser et al. 2022, NCFE 2019 | Curated Indian glossary with real company examples, worked arithmetic, advice redirects, PII masking |
| Practise investing without risk | R10 (contrast), Barber & Odean 2000, Odean 1998, Goetzmann & Kumar 2008 | Deterministic double-entry ledger, look-ahead-safe replay, behaviour metrics grounded in behavioural finance, verified AI debrief |
| Protect users and stay compliant | SEBI IA Regulations, DPDP Act 2023, RFC 9700, NIST SP 800-63B | Educational-only outputs, per-user data isolation, rotating refresh tokens, password blocklist, account deletion |

### 21.4 Research gap

Individual parts of RegIntel exist in prior work: financial knowledge graphs, financial RAG,
numeric QA benchmarks, citation generation and financial-literacy tools. What the reviewed work
does not combine is: (1) a single evidence chain from filing page to fact, graph edge, chart point
and AI sentence; (2) deterministic, validated numbers with language models restricted to
rewriting verified data; (3) learning tools (glossary tutor and practice portfolio) tied to the
same verified company data; and (4) Indian regulatory filings and an explicit no-advice design.
This is a gap in the selected literature and in integration, not a claim that no system anywhere
has any of these features.

---

## 22. Glossary of project terms

| Term | Meaning |
|---|---|
| DRHP / RHP | Draft Red Herring Prospectus / Red Herring Prospectus: SEBI offer documents filed before an IPO |
| CIN / ISIN | Corporate Identity Number (Indian company registry) / International Securities Identification Number |
| PAT | Profit After Tax |
| EPS | Earnings Per Share |
| FII / DII | Foreign / Domestic Institutional Investors |
| NPA, CASA | Non-Performing Assets; Current and Savings Account ratio (bank metrics) |
| HHI | Herfindahl-Hirschman Index, a concentration measure |
| ECREx | Evidence-Constrained Regulatory Extraction (the M1 pipeline) |
| RAG | Retrieval-Augmented Generation |
| RRF | Reciprocal Rank Fusion |
| Fact pack | The compact, database-built input given to a language model |
| Evidence ID | Identifier linking a fact to its document version, page, quote and bounding box |
| Replay | Simulating trading from a past start date without seeing later prices |
| Look-ahead bias | Using information that would not have been available at the simulated time |
| SEBI | Securities and Exchange Board of India |
| DPDP Act | India's Digital Personal Data Protection Act, 2023 |
| NSE | National Stock Exchange of India |
