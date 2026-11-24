# RegIntel Finance: Phase-Gated Build Guide for Antigravity

**Project**: RegIntel Finance, an Evidence-Grounded Regulatory Filing Knowledge Graph & Financial Learning Platform  
**Institution**: DCET, MIT-WPU, Pune  
**Domain**: Financial NLP, Knowledge Graphs, Evidence-Grounded AI, Financial Learning  
**Team**: Artham Sinha (M4), Parth Pandya (M1), Shreya Pawar (M3), Yash Parkhi (M2)  
**Guide**: Dr. Sarika Bobde  

This file is the single source of truth for building the project with Antigravity. It has four parts:
- **Part A**: What we are building and why (problem statement, scope, architecture, shared contracts).
- **Part B**: Rules the agent must follow at all times.
- **Part C**: The phase-gate protocol (how we move from one sub-module to the next).
- **Part D**: The phases and sub-modules, each with a ready-to-paste prompt, acceptance checks and a review gate.

**Golden rule**: no phase starts until the previous phase is reviewed and explicitly approved. Inside a phase, no sub-module starts until the previous sub-module passes its gate.

---

## PART A: Project Understanding

### A1. Problem Statement
Important facts about Indian listed and IPO-bound companies sit across long regulatory filings (DRHPs, RHPs, prospectuses, annual reports), dense tables and dated market data. A normal user faces four problems:
1. **Findability**: Ownership, subsidiaries, promoters, customers/suppliers, revenue mix, risks and use of IPO proceeds are buried in hundreds of pages.
2. **Verifiability**: Most AI tools give answers without a trustworthy route back to the exact page and passage.
3. **Comparability**: Numbers from two companies are often not comparable (annual vs quarterly, consolidated vs standalone, lakh vs crore) and tools silently compare them anyway.
4. **Learnability**: Beginners see jargon like PAT margin or promoter holding with no connection to the company they are inspecting, and no safe place to practice.

### A2. Proposed Solution
RegIntel Finance is a platform where every fact, graph edge, table cell and chart point is bound to an evidence ID that opens the original PDF page and span. It has four modules:
- **M1 Corporate Intelligence (ECREx)** (Parth): Ingest filings, extract facts/relations, resolve entities, validate with evidence, build the corporate knowledge graph.
- **M2 Comparison & Dashboard** (Yash): Search companies, align metrics safely, graph-augmented RAG Q&A, charts, network view, PDF evidence viewer.
- **M3 Financial Terms** (Shreya): Source-linked glossary, context-aware explanations, worked examples, comprehension tasks.
- **M4 Virtual Portfolio** (Artham): Deterministic virtual trading ledger, holdings, returns and risk analytics on dated price snapshots.

### A3. Six-Week Pilot Scope (hard boundaries)
- **In scope**:
  - 3–5 companies, about 10 public English filings. Text PDFs first, OCR only when needed.
  - Annual financial metrics, 30–50 glossary terms, dated CSV price snapshots.
  - Pilot corpus (SEBI public filings):
    - **Waaree Energies Ltd.** (DRHP/RHP, 2024): primary solar company.
    - **Premier Energies Ltd.** (DRHP/RHP, 2024): same-sector peer for comparable metrics.
    - **Vikram Solar Ltd.** (RHP + Addenda, 2025): comparison and document versioning.
    - **SAEL Industries Ltd.** (DRHP + Corrigendum + Addendum, 2025–26): version-control case.
- **Out of scope**:
  - Price prediction, live trade execution, broad multilingual support, model training or fine-tuning.
  - Coverage expands only after extraction and evidence checks pass.

### A4. Core Design Principles
1. **Evidence first**: No accepted fact without a document version, page and span.
2. **Separate candidate generation from acceptance**: LLMs and NER propose; validators and humans accept.
3. **Numbers come from validated facts, never from LLM prose**: LLMs may only paraphrase or explain.
4. **Deterministic where money or math is involved**: Python Decimal, SQL transactions.
5. **Abstain when unsupported**: "Unavailable" and "I cannot support this from the filings" are valid outputs.
6. **Explicit warnings for mixed periods, bases or units**.
7. **Reproducibility**: Docker Compose, lockfiles, versioned corpus, seeded data.

### A5. Technology Stack (decisions locked)
- **Frontend**: React + TypeScript + Vite + Tailwind CSS (configured from the tokens) + Radix UI primitives.
- **Charts / graph / PDF**: ECharts, Cytoscape.js, PDF.js (every chart point / edge bound to evidence IDs).
- **Backend**: Python 3.11+, FastAPI, Pydantic v2 (versioned REST `/v1/...`).
- **ORM / migrations**: SQLAlchemy 2.x + Alembic (repository layer; atomic transactions).
- **Jobs**: Celery + Redis (parsing jobs, bounded retries).
- **Parsing**: Docling + Tesseract (OCR fallback) (reading order, tables, page provenance, bbox).
- **Entity tooling**: spaCy EntityRuler + RapidFuzz (alias detection and fuzzy suggestions).
- **Embeddings**: BGE-small-en-v1.5 (384-dim, CPU is fine).
- **Vector + lexical**: PostgreSQL + pgvector (exact search first) + BM25 (hybrid retrieval).
- **LLM**: Gemini API with Pydantic schemas (no model training).
- **Graph**: Neo4j (a rebuildable projection of SQL facts).
- **Storage**: PostgreSQL (canonical), object/file storage (original PDF bytes).
- **Infra**: Docker Compose, Git, lockfiles.
- **Optional / baseline**: FinBERT + SpERT (appear on architecture diagrams; use only as an optional comparison baseline, not required for the pilot).

### A6. Shared Contracts (every module must obey)
#### Shared response envelope (all API responses)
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

#### Core entities (canonical SQL, summarized)
- `company` (company_id, canonical_name, cin, isin, sector, aliases)
- `document` (document_id, company_id, filing_type, title, source_url)
- `document_version` (version_id, document_id, sha256, version_label, supersedes_version_id, storage_ref, ingested_at)
- `page` / `block` / `table` / `table_cell` (with bbox and page numbers)
- `chunk` (chunk_id, version_id, page_start, page_end, section, text, embedding vector(384), tsv)
- `evidence` (evidence_id, version_id, page, bbox, quote, section, table_id)
- `fact` (fact_id, subject_entity_id, relation_or_metric, object_entity_id or value, unit, period, basis, evidence_ids, status [candidate, accepted, rejected, conflict], extraction_run_id)
- `review_item` (review_id, fact_id, reason, reviewer, decision, decided_at)
- `outbox_event` (event_id, event_type, payload, status) for graph projection
- `glossary_term`, `portfolio`, `order`, `ledger_entry`, `holding`, `price_snapshot` (added in later phases)

#### Relation types (closed set)
`OWNS`, `PROMOTER_OF`, `SUBSIDIARY_OF`, `SUPPLIES_TO`, `AUDITS`, `LENDS_TO`. Anything else is rejected.

#### API ownership
- **M1 (Parth)**: `POST /v1/filings`, `GET /v1/companies/{id}/facts`, `GET /v1/evidence/{id}`
- **M2 (Yash)**: `POST /v1/compare`, `GET /v1/companies/{id}/graph`, `GET /v1/quotes`
- **M3 (Shreya)**: `POST /v1/terms/explain` (inputs: term_id, metric_id, period, evidence_ids)
- **M4 (Artham)**: `POST /v1/portfolios/{id}/orders`, `GET /v1/portfolios/{id}/analytics`

### A7. Frontend Design Language (binding for every screen)
- **Principles**: Restraint, Content first, Consistency, Honest states, Evidence is always one click away (EvidenceChip).
- **Design tokens** (`frontend/src/design/tokens.ts` + CSS variables):
  - `--bg`: `#FFFFFF`
  - `--surface`: `#F7F8FA`
  - `--surface-raised`: `#FFFFFF` + 1px border
  - `--border`: `#E4E7EB`
  - `--text`: `#1F2933`
  - `--text-muted`: `#52606D`
  - `--text-subtle`: `#7B8794`
  - `--primary`: `#1F4E79`
  - `--primary-hover`: `#183D5F`
  - `--primary-soft`: `#E8EFF6`
  - `--success`: `#2E7D5B` (soft `#E6F2EC`)
  - `--warning`: `#B7791F` (soft `#FBF3E2`)
  - `--danger`: `#B23A48` (soft `#F9E8EA`)
  - `--info`: `#3B6EA5` (soft `#E8F0F8`)
  - `--highlight`: `#FFF3C4` (PDF evidence highlight only)
  - Categorical chart palette (max 6 series): `#1F4E79`, `#5B8DB8`, `#7A8B99`, `#B08D57`, `#4F7F6F`, `#8C6B7E`.
- **Typography**: Inter (system UI fallback), tabular figures (`font-variant-numeric: tabular-nums`), right-aligned in tables.
- **Anti-"vibe-coded" checklist**: No neon/gradients, no decorative emoji/illustrations, no fake/unlabeled demo data, honest units/period/basis, WCAG AA contrast, desktop & tablet screenshots captured for verification.
- **Component library** (built once in M1.0a, reused everywhere): Radix UI primitives + Tailwind CSS configured from tokens.

---

## PART B: Workspace Agent Rules

Follow these 11 rules in every task, without exception:

1. **SCOPE DISCIPLINE**
   - Work ONLY on the sub-module named in the current prompt. Do not scaffold, stub or "get ahead" on later sub-modules or modules.
   - If you believe something outside the current scope is needed, STOP and ask. Do not silently expand scope.
   - Do not rename, delete or restructure existing files or contracts unless the prompt says so.

2. **READ BEFORE WRITING**
   - At the start of every task, read `REGINTEL_BUILD_GUIDE.md` (Parts A, B, C), `docs/PROGRESS.md` and the existing code relevant to the task. Summarize your understanding in 5-10 lines before coding.
   - Follow the technology stack and shared contracts in the guide exactly. If a library is unavailable or a design is infeasible, propose an alternative and WAIT for approval.

3. **EVIDENCE-FIRST INVARIANTS (never violate)**
   - No fact, relation, metric value, graph edge, chart point or table cell is accepted/displayed without at least one evidence_id that resolves to (document_version, page, span or table cell).
   - Never fabricate evidence IDs, page numbers, quotes or figures. If evidence is missing, mark the item unsupported/candidate, or abstain.
   - LLM output is a PROPOSAL only. Everything an LLM returns must pass Pydantic schema validation AND a source-support check before it can become an accepted fact.
   - Numeric values shown in comparisons or analytics come from validated SQL facts, never from LLM-generated text.

4. **CORRECTNESS RULES**
   - Use Python Decimal for all financial arithmetic. Never use float for money, ratios or ledger values.
   - Store units and normalize explicitly (lakh -> crore etc.). Store period (e.g. FY2024-25) and basis (consolidated/standalone, annual/quarterly) with every metric.
   - Reject or warn on mixed periods, mixed bases, mixed units. Return "unavailable" for zero denominators. Keep negative PAT as a loss.
   - Operations must be idempotent: re-running ingestion/extraction/projection must not duplicate rows.
   - Multi-step writes (orders, fact acceptance + outbox event) happen inside one SQL transaction.

5. **CODE QUALITY**
   - Python: type hints everywhere, Pydantic v2 models for all request/response/LLM schemas, SQLAlchemy 2.x style, Alembic migration for every schema change (never edit the DB by hand).
   - Frontend: TypeScript strict mode, typed API client generated from or matching the Pydantic schemas.
   - Small, single-purpose modules. Business logic in service layer, not in route handlers. Data access in repository layer.
   - No secrets in code. Use environment variables and a committed .env.example. Never commit real API keys.
   - Structured logging with request_id on every request and job.
   - Every public function and endpoint gets a docstring stating inputs, outputs and failure behavior.

6. **TESTING RULES**
   - Every sub-module ships with tests: unit tests for logic, API tests for endpoints, and at least one failure-path test per rule you implement.
   - Tests must run with one command (`pytest`, plus `npm test` for frontend) inside Docker Compose or the local venv.
   - Use small fixtures (a few real pages from the pilot filings), never the full PDFs, in unit tests.
   - Never mark a task done if any test is failing or skipped without a written reason.

7. **FAILURE HANDLING**
   - Fail loudly and specifically. No bare except, no swallowed errors. Return typed error states with codes and messages in the shared envelope.
   - External calls (Gemini, price sources) use timeouts, bounded retries with backoff, and a clear degraded-mode result. Cache validated data for API outages.

8. **DOCUMENTATION AND HANDOFF**
   - After finishing a sub-module, update `docs/PROGRESS.md` (what was built, files touched, how to run, known limitations, open questions).
   - Keep `README.md` accurate: how to start the stack, how to run tests, how to seed data.
   - Record every non-obvious decision in `docs/DECISIONS.md` with the reason.

9. **STOP CONDITION (very important)**
   - When the sub-module's acceptance checks pass, STOP. Output the completion report (format in Part C) and wait for the human to reply `APPROVED <sub-module id>`.
   - Do NOT start the next sub-module, even if it seems small or obvious. Do not ask "shall I continue?" and proceed on your own.

10. **HONESTY**
    - Report what is NOT working, what you could not verify, and any shortcuts taken. Never claim a test passed unless you ran it and saw it pass.
    - Do not invent accuracy numbers, benchmark results or learning gains. The project claims no results until the evaluation phase produces them.

11. **FRONTEND DESIGN RULES (apply to every UI task)**
    - Follow Part A7 (Frontend Design Language) exactly. Use ONLY the design tokens and the component library created in M1.0a. Never hard-code hex colors, font sizes or spacing in feature code.
    - The look is professional, minimal and calm: neutral greys plus one muted navy primary. NO neon, gradients, glows, glassmorphism, emoji, decorative illustrations or flashy animation.
    - Build real states for loading, empty, error, stale, warning and "unavailable". No blank screens, no dead buttons, no lorem ipsum.
    - Numbers: tabular figures, right-aligned in tables, units/period/basis shown, evidence chip or unavailable reason on every value.
    - Accessibility: WCAG AA contrast, keyboard operation, visible focus. Verify with automated checks (axe) in tests.
    - For every UI task, open the running app in the browser, capture screenshots of each new/changed screen at desktop width and a tablet width, and attach them to the Completion Report. Self-review them against the anti-"vibe-coded" checklist in A7 and list any deviations.

---

## PART C: Phase-Gate Protocol

### C1. How we work
1. Pick the next sub-module in order from Part D. Never skip or reorder.
2. Paste its Build Prompt into Antigravity.
3. When the agent stops, it must give a Completion Report (format below).
4. Run the Verification Prompt for that sub-module (a separate pass that audits, not builds).
5. Do your own manual Review Gate checklist.
6. If everything passes, reply to the agent: `APPROVED <id>` and log it in the tracker. If not, use the Fix Prompt template and repeat from step 3.
7. When all sub-modules in a phase are approved, run the Phase Exit Review (end of each phase). Only after `PHASE <n> APPROVED` do we start the next phase.

### C2. Completion Report format (the agent must output this)
```text
COMPLETION REPORT: <sub-module id and name>
1. What was built (bullet list, with file paths)
2. How to run it (exact commands)
3. Tests: list of test files, counts, and the actual pass/fail output summary
4. Acceptance checks: each check from the prompt, marked PASS / FAIL / NOT VERIFIED with evidence
5. Deviations from the prompt or the guide, and why
6. Known limitations and risks
7. Open questions for the human
8. docs/PROGRESS.md updated: yes/no
STOPPING. Awaiting "APPROVED <id>" or change requests.
```

### C3. Fix Prompt template
```text
The review of <sub-module id> found these issues:
1. <issue, with file/endpoint/test where seen>
2. <issue>
Fix ONLY these issues. Do not refactor unrelated code and do not start the next sub-module.
Add or update tests that would have caught each issue. Re-run all tests of this sub-module and all earlier sub-modules to confirm no regression.
Output a new Completion Report and stop.
```

### C4. Regression rule
Before any sub-module is approved, the full test suite of all earlier approved sub-modules must still pass. A new sub-module that breaks an older one is not done.

### C5. Progress Tracker
| ID | Sub-module | Built | Verified | Approved |
|---|---|:---:|:---:|:---:|
| M1.0 | Foundation and scaffold | [ ] | [ ] | [ ] |
| M1.0a | Frontend design system | [ ] | [ ] | [ ] |
| M1.1 | Document registry and versioning | [ ] | [ ] | [ ] |
| M1.2 | Parsing pipeline (Docling and OCR) | [ ] | [ ] | [ ] |
| M1.3 | Structure-aware chunking and indexing | [ ] | [ ] | [ ] |
| M1.4 | Candidate extraction | [ ] | [ ] | [ ] |
| M1.5 | Entity resolution | [ ] | [ ] | [ ] |
| M1.6 | Evidence-constrained validation | [ ] | [ ] | [ ] |
| M1.7 | Review queue | [ ] | [ ] | [ ] |
| M1.8 | Facts and Evidence API | [ ] | [ ] | [ ] |
| M1.9 | Neo4j graph projection | [ ] | [ ] | [ ] |
| M1.10 | Ground truth and evaluation harness | [ ] | [ ] | [ ] |
| M1.11 | Module 1 final acceptance | [ ] | [ ] | [ ] |
| **PHASE 1 EXIT** | **Phase 1 Final Review** | | | [ ] |
| M2.x | (Phase 2 Comparison & Dashboard) | [ ] | [ ] | [ ] |
| **PHASE 2 EXIT** | **Phase 2 Final Review** | | | [ ] |
| M3.x | (Phase 3 Financial Terms) | [ ] | [ ] | [ ] |
| **PHASE 3 EXIT** | **Phase 3 Final Review** | | | [ ] |
| M4.x | (Phase 4 Virtual Portfolio) | [ ] | [ ] | [ ] |
| **PHASE 4 EXIT** | **Phase 4 Final Review** | | | [ ] |
| INT / EVAL / HANDOFF | Phases 5–7 | [ ] | [ ] | [ ] |

---

## PART D: Phases and Sub-modules

### PHASE 0: Workspace Priming (one time, before M1.0)
**Goal**: Give the agent the full project context and rules before it writes any code.

#### Prompt P0
1. Create documentation skeleton (`README.md`, `docs/PROGRESS.md`, `docs/DECISIONS.md`, `docs/GUIDE.md`, `.agent/rules.md`).
2. Read `REGINTEL_BUILD_GUIDE.md` fully and reply with:
   - a) Understanding of problem statement in own words (max 10 lines).
   - b) The four modules, owners, and dependencies.
   - c) The five most important invariants never to violate.
   - d) Ambiguities, contradictions, or risks.
   - e) Confirmation to stop after every sub-module and await `APPROVED <id>`.

---

### PHASE 1: MODULE 1, Corporate Intelligence (ECREx)
**Module goal**: Turn raw SEBI filings into validated, evidence-linked corporate facts and a knowledge graph, with a human review loop and measurable extraction quality.  
**Module output**: Corporate network (promoters, subsidiaries, associates, joint ventures, related parties), quantitative facts (ownership %, values, periods, basis) and source evidence (document, page, section, table, passage).  
**Example target output**: `ABC Holdings -- OWNS --> ABC Ltd | 51.2% | FY2024-25 | Source: DRHP, page 143`  
**Pipeline**: Filing sources → Docling parse → structure-aware chunking → candidate extraction → entity resolution → quantitative context extraction → source-evidence linking → evidence-constrained validation (pass → Validated Fact → Neo4j; fail → human review/revalidate).

#### M1.0: Foundation and Scaffold
- **Purpose**: A reproducible skeleton that every later sub-module plugs into.
- **Scope**: Monorepo skeleton, Docker Compose (Postgres+pgvector, Neo4j, Redis, FastAPI, Celery, React+Vite frontend), settings, structured logging with `request_id`, shared response envelope, central error handling, `/v1/health`, initial Alembic migration (`alembic_sanity`), Celery ping task, tests, no domain logic.
- **Acceptance checks**: A1-A6.


