# RegIntel Finance: Phase-Gated Build Guide
**Single Source of Truth**

- **Project**: RegIntel Finance — Evidence-Grounded Regulatory Filing Knowledge Graph & Financial Learning Platform
- **Institution**: DCET, MIT-WPU, Pune
- **Domain**: Financial NLP, Knowledge Graphs, Evidence-Grounded AI, Financial Learning
- **Team**: Artham Sinha (M4), Parth Pandya (M1), Shreya Pawar (M3), Yash Parkhi (M2)
- **Guide**: Dr. Sarika Bobde

---

## PART A: Project Understanding

### A1. Problem Statement
Important facts about Indian listed and IPO-bound companies sit across long regulatory filings (DRHPs, RHPs, prospectuses, annual reports), dense tables, and dated market data. A normal user faces four problems:
1. **Findability**: Ownership, subsidiaries, promoters, customers/suppliers, revenue mix, risks, and use of IPO proceeds are buried in hundreds of pages.
2. **Verifiability**: Most AI tools give answers without a trustworthy route back to the exact page and passage.
3. **Comparability**: Numbers from two companies are often not comparable (annual vs quarterly, consolidated vs standalone, lakh vs crore) and tools silently compare them anyway.
4. **Learnability**: Beginners see jargon like PAT margin or promoter holding with no connection to the company they are inspecting, and no safe place to practice.

### A2. Proposed Solution
RegIntel Finance is a platform where every fact, graph edge, table cell, and chart point is bound to an evidence ID that opens the original PDF page and span.
- **M1 Corporate Intelligence (ECREx)** (Parth): Ingest filings, extract facts/relations, resolve entities, validate with evidence, build corporate knowledge graph.
- **M2 Comparison & Dashboard** (Yash): Search companies, align metrics safely, graph-augmented RAG Q&A, charts, network view, PDF evidence viewer.
- **M3 Financial Terms** (Shreya): Source-linked glossary, context-aware explanations, worked examples, comprehension tasks.
- **M4 Virtual Portfolio** (Artham): Deterministic virtual trading ledger, holdings, returns and risk analytics on dated price snapshots.

### A3. Six-Week Pilot Scope (Hard Boundaries)
- **In Scope**:
  - 3–5 companies, ~10 public English filings. Text PDFs first, OCR fallback when needed.
  - Annual financial metrics, 30–50 glossary terms, dated CSV price snapshots.
  - Pilot corpus (SEBI filings):
    - *Waaree Energies Ltd.* (DRHP/RHP, 2024): primary solar company.
    - *Premier Energies Ltd.* (DRHP/RHP, 2024): peer for comparable metrics.
    - *Vikram Solar Ltd.* (RHP + Addenda, 2025): comparison and document versioning.
    - *SAEL Industries Ltd.* (DRHP + Corrigendum + Addendum, 2025–26): version control case.
- **Out of Scope**:
  - Price prediction, live trade execution, broad multilingual support, model training/fine-tuning.
  - Coverage expands only after extraction and evidence checks pass.

### A4. Core Design Principles
1. **Evidence First**: No accepted fact without document version, page, and span.
2. **Separate Candidate Generation from Acceptance**: LLMs and NER propose; validators and humans accept.
3. **Deterministic Math**: Numbers come from validated facts, never LLM prose. Python `Decimal`, SQL transactions.
4. **Abstain When Unsupported**: "Unavailable" and "I cannot support this from the filings" are valid outputs.
5. **Explicit Warnings**: For mixed periods, bases, or units.
6. **Reproducibility**: Docker Compose, lockfiles, versioned corpus, seeded data.

### A5. Technology Stack (Decisions Locked)
- **Frontend**: React + TypeScript + Vite + Tailwind CSS (configured strictly from design tokens) + Radix UI primitives.
- **Charts / Graph / PDF**: ECharts, Cytoscape.js, PDF.js (every chart point/edge bound to evidence IDs).
- **Backend**: Python 3.11+, FastAPI, Pydantic v2 (REST `/v1/...`).
- **ORM / Migrations**: SQLAlchemy 2.x + Alembic (repository layer; atomic transactions).
- **Jobs**: Celery + Redis (parsing jobs, bounded retries).
- **Parsing**: Docling + Tesseract (OCR fallback) — reading order, tables, page provenance, bounding box.
- **Entity Tooling**: spaCy EntityRuler + RapidFuzz (alias detection and fuzzy suggestions).
- **Embeddings**: BGE-small-en-v1.5 (384-dim, CPU friendly).
- **Vector + Lexical**: PostgreSQL + pgvector (exact search first) + BM25 hybrid retrieval.
- **LLM**: Gemini API with Pydantic schemas (no model training).
- **Graph**: Neo4j (rebuildable projection of SQL facts).
- **Storage**: PostgreSQL (canonical), Object/File storage (original PDF bytes).
- **Infra**: Docker Compose, Git, lockfiles.
- **Optional/Baseline**: FinBERT + SpERT (only optional comparison baseline).

### A6. Shared Contracts
- **Shared Response Envelope**:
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
- **Relation Types (Closed Set)**: `OWNS`, `PROMOTER_OF`, `SUBSIDIARY_OF`, `SUPPLIES_TO`, `AUDITS`, `LENDS_TO`. Anything else is rejected.
- **Endpoints Ownership**:
  - M1: `POST /v1/filings`, `GET /v1/companies/{id}/facts`, `GET /v1/evidence/{id}`
  - M2: `POST /v1/compare`, `GET /v1/companies/{id}/graph`, `GET /v1/quotes`
  - M3: `POST /v1/terms/explain`
  - M4: `POST /v1/portfolios/{id}/orders`, `GET /v1/portfolios/{id}/analytics`

### A7. Frontend Design Language & Anti-"Vibe-Coded" Rules
- **Aesthetic**: Serious financial research tool (Bloomberg-lite / clean regulatory dashboard). Calm, minimal, information-dense.
- **Tokens**:
  - `--bg`: `#FFFFFF`, `--surface`: `#F7F8FA`, `--surface-raised`: `#FFFFFF` + 1px border
  - `--border`: `#E4E7EB`, `--text`: `#1F2933`, `--text-muted`: `#52606D`, `--text-subtle`: `#7B8794`
  - `--primary`: `#1F4E79`, `--primary-hover`: `#183D5F`, `--primary-soft`: `#E8EFF6`
  - `--success`: `#2E7D5B` (`#E6F2EC`), `--warning`: `#B7791F` (`#FBF3E2`), `--danger`: `#B23A48` (`#F9E8EA`), `--info`: `#3B6EA5` (`#E8F0F8`)
  - `--highlight`: `#FFF3C4` (PDF evidence highlight only)
  - Palette: `#1F4E79`, `#5B8DB8`, `#7A8B99`, `#B08D57`, `#4F7F6F`, `#8C6B7E`
- **Typography**: Inter (fallback system sans), numbers strictly right-aligned with `tabular-nums`.
- **Anti-Vibe-Coded Checklist**:
  - No gradients, glow, neon, gradient text, or dark-mode sci-fi aesthetics.
  - No emoji or decorative illustrations in UI.
  - No synthetic data without "synthetic/demo" tag.
  - Units, periods, bases, and evidence chips for every number.
  - Radix UI accessible primitives + strict design tokens.
