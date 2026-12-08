# RegIntel Finance

> Capstone project by a team of 4 at MIT World Peace University, Pune (Guide: Dr. Sarika Bobde).  
> **My contribution (Parth Pandya):** document extraction module and the six rule-based validation checks.

An evidence-grounded regulatory filing knowledge graph and financial learning platform for Indian listed and IPO-bound companies. Every fact, graph edge, table cell, and chart point is bound to an immutable evidence ID linking directly to the underlying regulatory filing (DRHP/RHP/prospectus/annual report) page and text span, resolving critical challenges in findability, verifiability, comparability, and learnability.

- **Corpus Version**: `m1-v1`
- **Schema Version**: `1.0` (Frozen M1 Contract)
- **Institution**: DCET, MIT-WPU, Pune
- **Guide**: Dr. Sarika Bobde

---

## Architecture and Project Structure

```
├── backend/                  # FastAPI backend, Celery workers, domain services
│   ├── app/                  # Application code
│   │   ├── api/v1/           # Public & ingestion REST endpoints
│   │   ├── models/           # SQLAlchemy 2.x models
│   │   ├── repositories/     # Repository query layer
│   │   ├── services/         # Extraction, resolution, validation, review, graph
│   │   └── scripts/          # E2E demo, seeders, evaluation scripts
│   ├── alembic/              # Database migration versions 0001-0010
│   └── tests/                # Comprehensive test suites (E2E, API, unit)
├── frontend/                 # React + TypeScript + Vite frontend
│   ├── src/
│   │   ├── api/client.ts     # Strongly typed client generated from OpenAPI
│   │   ├── design/           # Strict Part A7 design tokens (Tailwind CSS)
│   │   └── pages/            # Company Page, Review Queue, Health Dashboard
├── infra/                    # Docker Compose, Dockerfiles, Postgres init
├── data/                     # Manifests, fixtures, and m1_seed_dump.sql
├── eval/                     # Gold benchmark sets, evaluation harness, splits
└── docs/                     # OpenAPI 3.1 spec, M1_CONTRACT.md, M1_REPORT.md
```

---

## Accounts, sign-in and your data

RegIntel Finance has real accounts. Market data, company intelligence, Compare tables and the
glossary are public. An account is needed for the Virtual Portfolio, the Financial Terms chat,
AI summaries, filing Q&A and debriefs.

- **Sign-up** sends a 6-digit code by email; sign-in works once the address is confirmed.
  Forgotten passwords are reset with an emailed code. Email setup: `docs/EMAIL_SETUP.md`.
- **Sessions:** a 15-minute access token kept in browser memory only, and a rotating 7-day
  refresh cookie (httpOnly, scoped to `/v1/auth`). Changing or resetting the password signs out
  every other device.
- **Roles:** USER (everyone who signs up) and ADMIN (created only by
  `PYTHONPATH=. python -m app.scripts.seed_users` from `SEED_ADMIN_EMAIL` and `SEED_ADMIN_PASSWORD`).
  The admin console at `/admin` is ADMIN only.
- **Your data is yours:** every portfolio, order, ledger row, holding, decision snapshot,
  debrief, chat session and message carries the owner's account id, and every query filters on
  it. Another account's data answers "not found". Deleting your account deletes all of it.
- **Limits:** AI features are limited per user per hour (`SUMMARY_PER_USER_PER_HOUR`,
  `CHAT_PER_USER_PER_HOUR`, `DEBRIEF_PER_USER_PER_HOUR`) and for everyone together
  (`AI_GLOBAL_PER_HOUR`). Reaching one gives a plain message with the wait time.

Required secrets outside development (names only; values go in your local `.env`):
`JWT_SECRET`, `OTP_PEPPER`, the `SMTP_*` settings and `MAIL_FROM`. See `.env.example`.

**Upgrading an older database:** run `PYTHONPATH=. python -m app.scripts.backup_user_data`
(exports per-user tables to `data/backups/`), then `alembic upgrade head`, then `seed_users`.
Rows from before accounts existed have no owner and are never shown to users. An admin can count,
export or purge them with `python -m app.scripts.legacy_data --admin-email <admin> counts|export|purge`.

**Tests for accounts:** `pytest backend/tests/api/test_auth*.py backend/tests/api/test_owner_isolation.py`,
`npm test` and `npm run test:auth-e2e` in `frontend/`, and the manual rows in
`docs/REGINTEL_MANUAL_TEST_PLAN.md` (`backend/tests/manual/auth_manual_run.py`).

## Clean-Clone Quick Start

### 1. Prerequisites
- Docker & Docker Compose **OR** Python 3.11+ and Node.js 18+
- Git

### 2. Environment Configuration
```bash
# Clone the repository
git clone https://github.com/regintel/regintel-finance.git
cd regintel-finance

# Copy environment variables
cp .env.example .env
```

---

## Starting Stack with Docker Compose

Launch the complete stack (PostgreSQL with pgvector, Redis, Neo4j, FastAPI API, Celery Worker, Vite Frontend):

```bash
# 1. Start all multi-service containers
docker compose -f infra/docker-compose.yml up -d --build

# 2. Check health endpoint
curl http://localhost:8000/v1/health

# 3. Seed baseline SQL corpus and rebuild Neo4j graph
docker compose -f infra/docker-compose.yml exec -T postgres psql -U postgres -d regintel < data/m1_seed_dump.sql
docker compose -f infra/docker-compose.yml exec api python -m app.scripts.rebuild_graph

# 4. Open the interactive demo in your browser
# Company Page: http://localhost:5173/#company
# Review Queue: http://localhost:5173/#review
# System Health: http://localhost:5173/#health
```

---

## Running Locally (Without Docker)

### 1. Backend Setup
```bash
# Create and activate virtual environment
python -m venv .venv
.\.venv\Scripts\activate

# Install dependencies
pip install -e backend/[dev]

# Set python path
$env:PYTHONPATH="backend"
```

### 2. Run Database Migrations & Seed Baseline Data
```bash
# Run migrations to head
alembic -c backend/alembic.ini upgrade head

# Apply SQL seed dump
psql -U postgres -d regintel -f data/m1_seed_dump.sql

# Rebuild Neo4j graph projection (auto-falls back to in-memory store if offline)
python -m app.scripts.rebuild_graph
```

### 3. Run the E2E Demo & Verification Script
```bash
# Runs full pipeline (ingest -> parse -> index -> extract -> resolve -> validate -> review -> graph -> public API -> idempotency assert)
python -m app.scripts.run_e2e_demo
```

### 4. Start Backend Server
```bash
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

### 5. Frontend Setup & Launch
```bash
cd frontend
npm install
npm run dev
# App will be accessible at http://localhost:5173
```

---

## Interactive Demo Page Walkthrough (Acceptance Check L2)

### 1. Corporate Intelligence & Filing Evidence (M1)
1. Open `http://localhost:5173/#company` in your browser.
2. **Search Company**: Type `Waaree` or click the quick picker pill for `Waaree Energies Limited`.
3. **Inspect Knowledge Graph**:
   - Interact with the Cytoscape 1-2 hop graph canvas (drag, zoom, pan).
   - Toggle between **1 Hop** and **2 Hops** to explore promoters (`Hitesh Chimanlal Doshi`) and subsidiaries (`Waaree Solar Americas Inc.`).
   - Click on any relationship edge (e.g., `PROMOTER_OF` or `SUBSIDIARY_OF`) to immediately open the supporting evidence.
4. **Inspect Accepted Facts**:
   - View validated quantitative financial metrics (e.g. `Revenue from Operations`: ₹ 11,398.33 crore; `PAT / Net Profit`: ₹ 1,274.38 crore).
   - Click **Inspect Evidence** on any fact row.
5. **Evidence & PDF Viewer**:
   - The verification slide-over modal displays the verbatim quote callout with page coordinate bounding boxes (`[50, 100, 550, 130]`).
   - The embedded PDF.js streaming viewer jumps directly to the source page (e.g. `#page=84`) with full HTTP byte-range support.

### 2. Beginner Financial Comparison & "At a Glance" Cards (M2)
1. Open `http://localhost:5173/#compare` in your browser.
2. **Select Peers**: Pick `INFY` and `TCS` from the comparative dropdowns.
3. **Simple vs Detailed View**:
   - Toggle between **Simple (Plain English)** and **Detailed (Full Analysis)**.
   - Note the calibrated 60–120 word beginner summary with zero banned statistical jargon (no `beta`, `z-score`, or `skewness`).
4. **"At a Glance" Visual Cards**:
   - Inspect the 4 newcomer-tested cards: **Size & Stability**, **Valuation & Value**, **Growth & Trajectory**, and **Financial Health**.
   - Hover the plain-language tooltips for intuitive explanations without financial jargon.

### 3. Virtual Portfolio Simulator & Historical Replay (M4)
To run the full simulator demo offline without requiring live network calls:
```bash
# Seed demo live practice portfolio, historical replay scenario, and cached debriefs
$env:PYTHONPATH="backend"
python -m app.scripts.seed_m4_demo
```
1. Open `http://localhost:5173/#portfolio` in your browser.
2. **Replay Mode & Simulation Clock**:
   - Switch between **Live Practice** and **Replay Mode**.
   - Select the historical scenario `2022 Post-Pandemic Inflation & Rate Cycle (2022-01-03 to 2022-06-30)`.
   - Click **+1 Day** or **+1 Week** on the time controller to step through trading history. Notice that market quotes and company financials strictly adhere to point-in-time rules without look-ahead bias.
3. **Order Ticket with Decision Journal**:
   - Select a stock (e.g., `RELIANCE` or `INFY`).
   - Switch between **Shares** and **Amount (₹)** to trade by fixed rupee allocation.
   - Expand the **Decision Journal** (optional, non-blocking): select reasons (*"I understand the business"*, *"The price relative to profit looks low"*), choose a planned holding horizon (*"Months"*), and enter private notes.
   - Click **Review Order** and **Confirm Order** — observe the deterministic, fee-adjusted order execution and immutable snapshot capture.
4. **Performance, Health & Baselines**:
   - Switch to the **Analytics & Health** tab to inspect the 4 health checklist items (Diversification, Single-stock limit, Cash cushion, Fee drag) and return attribution against the Nifty 50 benchmark.
5. **Debrief v2 & Extras**:
   - Open the **Debrief** tab to read the non-judgmental feedback (Simple and Detailed tabs) generated from verified fact packs with 100% deterministic arithmetic.
   - Visit the **What-if & Goals** tab to evaluate personal practice checklists and historical stress view against major market falls.

---

## Running Test Suites and Verification

```bash
# 1. Run strict E2E Vertical Slice and Idempotency test (L1 Check)
$env:PYTHONPATH="backend"
.\.venv\Scripts\python.exe -m pytest backend/tests/api/test_m1_vertical_slice_e2e.py -v

# 2. Run the complete backend test suite across all sub-modules M1.0 to M1.11
.\.venv\Scripts\python.exe -m pytest backend/tests -v

# 3. Run evaluation harness against frozen ground truth (Pipeline V1 vs V0)
.\.venv\Scripts\python.exe eval/run_eval.py

# 4. Code quality & linting
.\.venv\Scripts\ruff check backend/

# 5. Frontend build & TypeScript type check
cd frontend
npm run build
```

---

## Frozen API Contract & Documentation

- **Contract Specification**: [docs/M1_CONTRACT.md](docs/M1_CONTRACT.md)
- **OpenAPI 3.1 Specification**: [docs/openapi.json](docs/openapi.json)
- **Generated TypeScript Client**: [frontend/src/api/client.ts](frontend/src/api/client.ts)
- **Module 1 Final Acceptance Report**: [docs/M1_REPORT.md](docs/M1_REPORT.md)
- **Evaluation Report & Benchmarks**: [eval/REPORT.md](eval/REPORT.md) & [eval/FROZEN.md](eval/FROZEN.md)
- **Project Progress Tracker**: [docs/PROGRESS.md](docs/PROGRESS.md)

---

## Core Team & Roles
- **M1 Corporate Intelligence (ECREx)**: Parth Pandya (M1)
- **M2 Comparison & Dashboard**: Yash Parkhi (M2)
- **M3 Financial Terms**: Shreya Pawar (M3)
- **M4 Virtual Portfolio**: Artham Sinha (M4)
- **Guide**: Dr. Sarika Bobde (DCET, MIT-WPU, Pune)
