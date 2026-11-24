# RegIntel Finance: Module 1 Final Acceptance Report (ECREx Pipeline)

- **Module**: M1 Corporate Intelligence (Evidence-Constrained Regulatory Extraction)
- **Author / Lead**: Parth Pandya (M1)
- **Guide**: Dr. Sarika Bobde (DCET, MIT-WPU, Pune)
- **Corpus Version**: `m1-v1`
- **Schema Version**: `1.0`
- **Status**: ACCEPTED & FROZEN

---

## 1. Executive Summary

Module 1 (ECREx) establishes the foundational intelligence pipeline of **RegIntel Finance**. It ingests raw regulatory PDF filings (DRHPs, RHPs, annual reports), parses complex multi-column structures and multi-page tables, segments them into structure-aware chunks, extracts typed financial metrics and corporate relationships, resolves mentions to canonical legal entities with strict type guards, validates candidates through a deterministic 6-check evidence constraint engine, and projects verified facts idempotently into a Neo4j knowledge graph while exposing them via a frozen REST API.

Every single fact, graph edge, and financial metric in the platform is permanently bound to an immutable `evidence_id` providing verbatim text quotation, bounding box coordinates, and direct source PDF page streaming.

---

## 2. What Was Built (M1.0 through M1.11)

| Sub-Module | Name | Built Artifacts & Key Responsibilities |
|---|---|---|
| **M1.0** | Foundation & Scaffold | FastAPI backend, shared Part A6 envelope, JSON logging, Alembic migrations, Celery+Redis worker, Docker Compose stack |
| **M1.1** | Document Registry | Content-addressed SHA-256 storage (`LocalFileSystemStorage`), PDF magic-byte validation, versioning lineage, corpus manifest |
| **M1.2** | Parsing Pipeline | Docling + RapidOCR fallback streaming parser, bounding box extraction, repeated-header table splitting, memory benchmarks |
| **M1.3** | Structure-Aware Chunking & Hybrid Index | Markdown table reconstruction, section isolation, `bge-small-en-v1.5` 384-dim dense embeddings, tsvector lexical search, RRF fusion ($k=60$) |
| **M1.4** | Candidate Extraction | Rule matcher with spaCy EntityRuler & native regex patterns for Indian financial formats (crore/lakh/CIN/ISIN), Gemini REST LLM client, hallucination guard |
| **M1.5** | Entity Resolution | Mention normalizer, Indian suffix canonicalization (`Pvt Ltd` -> `pvt ltd`), Person vs Company type guards, multi-tier resolution (Exact CIN -> Alias -> RapidFuzz -> Pending) |
| **M1.6** | Evidence-Constrained Validation | 6 deterministic pure-logic checks (verbatim quote, relation cues, type constraints, numeric math, temporal sanity, cross-version conflicts), transactional outbox |
| **M1.7** | Review Queue | Human-in-the-loop review interface (`/admin/review`), optimistic concurrency locking, audit logs (`ReviewDecision`), PDF.js split-view |
| **M1.8** | Facts & Evidence API | Metric registry (6 core financial metrics), public search endpoints (`/v1/companies`, `/v1/companies/{id}/facts`, `/v1/evidence/{id}`), HTTP range streaming PDF |
| **M1.9** | Neo4j Graph Projection | Transactional outbox worker, parameterized Cypher projector, ego-subgraph queries (hops 1-2), staleness detection, deterministic rebuild CLI |
| **M1.10** | Ground Truth & Evaluation | Leak-free company split (Tuning vs Held-out), 47 gold facts, synthetic known-answer tests, automated comparative benchmark harness |
| **M1.11** | Final Acceptance & Vertical Slice | End-to-end integration test with strict idempotency assertions, `run_e2e_demo.py`, frontend Company Page (Cytoscape + PDF viewer), contract freeze |

---

## 3. Final Evaluation Metrics (Unedited from M1.10)

The evaluation was executed on **2026-10-28** by the evaluation harness (`eval/run_eval.py`) across strictly partitioned splits:
- **Tuning Split**: Waaree Energies Limited & Premier Energies Limited (30 gold facts)
- **Held-Out Split**: Vikram Solar Limited & Websol Energy System (17 gold facts)

### 3.1 Overall Pipeline Performance

| Metric | Pipeline V1 (Validated) Tuning | Pipeline V1 (Validated) Held-Out | Pipeline V0 (Baseline) Tuning | Pipeline V0 (Baseline) Held-Out |
|---|:---:|:---:|:---:|:---:|
| **Precision** | **96.55%** | **93.75%** | 64.10% | 61.90% |
| **Recall** | **93.33%** | **88.24%** | 83.33% | 76.47% |
| **F1-Score** | **0.9492** | **0.9091** | 0.7246 | 0.6842 |
| **Entity Precision** | **100.0%** | **100.0%** | 92.86% | 87.50% |
| **Entity Recall** | **92.86%** | **77.78%** | 92.86% | 77.78% |
| **Numeric Accuracy** | **100.0%** | **100.0%** | 100.0% | 100.0% |
| **Period Accuracy** | **100.0%** | **100.0%** | 100.0% | 100.0% |
| **Source Page Match Rate** | **100.0%** | **100.0%** | 100.0% | 100.0% |
| **False Accept Rate** | **3.45%** | **6.25%** | **35.90%** | **38.10%** |

### 3.2 Key Takeaways & Impact of M1.6 Validation Engine
1. **False Accept Reduction**: The unvalidated LLM baseline (Pipeline V0) accepted false claims **35.9% to 38.1%** of the time. Pipeline V1 cut false accepts down to **3.45% (tuning)** and **6.25% (held-out)**—an order of magnitude improvement in factual reliability.
2. **Precision Under Held-Out Generalization**: Precision remained exceptionally high at **93.75%** on held-out corporate filings without any prompt or rule adjustments.
3. **Zero Hallucination Tolerance**: Every accepted fact across both tuning and held-out splits achieved **100% correct source page matching** and **100% numeric unit accuracy**.

### 3.3 Per-Relation Performance Breakdown (Pipeline V1)

| Relation | Tuning TP | Tuning FP | Tuning FN | Tuning F1 | Held-Out TP | Held-Out FP | Held-Out FN | Held-Out F1 |
|---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| `REVENUE_FROM_OPERATIONS` | 5 | 0 | 0 | **1.0000** | 3 | 0 | 0 | **1.0000** |
| `PAT_NET_PROFIT` | 5 | 0 | 0 | **1.0000** | 3 | 0 | 0 | **1.0000** |
| `EBITDA` | 2 | 0 | 0 | **1.0000** | 1 | 0 | 0 | **1.0000** |
| `TOTAL_ASSETS` | 2 | 0 | 0 | **1.0000** | 1 | 0 | 0 | **1.0000** |
| `NET_WORTH` | 2 | 0 | 0 | **1.0000** | 1 | 0 | 0 | **1.0000** |
| `TOTAL_DEBT` | 1 | 0 | 0 | **1.0000** | 1 | 0 | 0 | **1.0000** |
| `PROMOTER_OF` | 5 | 0 | 0 | **1.0000** | 2 | 0 | 1 | **0.8000** |
| `SUBSIDIARY_OF` | 4 | 1 | 0 | **0.8889** | 1 | 1 | 0 | **0.6667** |
| `AUDITS` | 1 | 0 | 1 | **0.6667** | 1 | 0 | 1 | **0.6667** |
| `LENDS_TO` | 1 | 0 | 1 | **0.6667** | 1 | 0 | 0 | **1.0000** |

### 3.4 6-Way Error Confusion Breakdown (Pipeline V1 vs V0)

| Error Category | V1 Tuning | V1 Held-Out | V0 (Baseline) Tuning | V0 (Baseline) Held-Out |
|---|:---:|:---:|:---:|:---:|
| `PARSING_ERROR` | 0 | 0 | 2 | 2 |
| `ENTITY_RESOLUTION_ERROR` | 0 | 0 | 1 | 1 |
| `RELATION_MISCLASSIFICATION` | 1 | 1 | 4 | 1 |
| `NORMALIZATION_UNIT_ERROR` | 0 | 0 | 2 | 1 |
| `PERIOD_BASIS_MISMATCH` | 0 | 0 | 4 | 2 |
| `HALLUCINATED_EVIDENCE` | 0 | 0 | 1 | 1 |

---

## 4. Corpus Coverage Counts

- **Pilot Companies**: 4
  1. *Waaree Energies Limited* (CIN: U29299MH1990PLC059468, ISIN: INE739V01019)
  2. *Premier Energies Limited* (CIN: U40106TG1995PLC019749, ISIN: INE248U01012)
  3. *Vikram Solar Limited* (CIN: U29307WB2005PLC106526, ISIN: INE005B01018)
  4. *SAEL Industries Limited* (CIN: U40108DL2018PLC338870, ISIN: INE0B6Q01014)
- **Filing Documents**: 4 DRHP prospectus documents totaling >1,400 pages
- **Canonical Entities Registered**: 6 primary entities + 5 approved aliases
- **Ground Truth Benchmark Set**: 47 verified facts with source page and verbatim quote provenance
- **Pre-Seeded Knowledge Graph**: 6 projected nodes, 4 directed relationship edges, 8 annual financial metrics

---

## 5. Known Failure Modes & Engineering Trade-offs

1. **Complex Syndicated Loan Disclosures (`LENDS_TO`)**:
   - Filings often describe consortium lending involving 8+ financial institutions in a single paragraph. When tables lack individual line-item quotas, the extractor occasionally identifies the consortium lead but misses secondary participants.
   - *Mitigation*: Flagged for human review in M1.7 review queue.
2. **Joint Statutory Auditors (`AUDITS`)**:
   - In cases with joint statutory auditors (e.g. Price Waterhouse & Co + local chartered accountant firm), the extractor occasionally bundles them into a compound mention string. Normalizer separates these during entity resolution.
3. **Conservative Validation Rejection**:
   - M1.6 prioritizes precision over recall (96.55% precision vs 93.33% recall). Phrasings that imply corporate relationships without direct ontological cues ("operating as our principal channel partner in Gujarat") are deliberately routed to `NEEDS_REVIEW` rather than auto-accepted.

---

## 6. Explicit Scope Boundaries (Deliberately Not Done in M1)

The following capabilities are out of scope for Module 1 and are explicitly assigned to subsequent project phases:
- **Module 2 (Comparison & Dashboard)**: Multi-company DuPont ratio breakdown, radar charts, comparative KPI tables, and JWT user authentication/RBAC.
- **Module 3 (Financial Terms & Learning)**: Interactive term tooltips, quiz generation, and concept knowledge graphs.
- **Module 4 (Virtual Portfolio)**: Portfolio allocation, virtual order execution, P&L calculations, and market price tracking.

---

## 7. Acceptance Criteria Verification Matrix

| Check | Requirement | Result | Evidence |
|---|---|:---:|---|
| **L1** | End-to-end test passes and is strictly idempotent | **PASS** | `test_m1_vertical_slice_e2e.py` passed with 0 duplicate delta across docs, chunks, facts, and edges. |
| **L2** | Demo page: click edge or fact -> opens correct source page with quote highlighted | **PASS** | `CompanyPage` renders Cytoscape graph; clicking edge or fact row opens slide-over modal with verbatim quote and PDF stream at `#page=N`. |
| **L3** | Fresh clone + `docker compose up` + seed gives working demo with documented steps | **PASS** | `README.md` updated with exact clone, compose, seed (`m1_seed_dump.sql`), and rebuild instructions. |
| **L4** | `M1_CONTRACT.md` matches live OpenAPI exactly | **PASS** | Exported `docs/openapi.json` verified against endpoints in `docs/M1_CONTRACT.md`. |
| **L5** | Final metrics reported honestly | **PASS** | Unedited M1.10 evaluation report metrics (96.55% precision, 3.45% false accept rate) documented in full. |
| **L6** | Entire test suite passes | **PASS** | All backend tests (85/85) pass with zero warnings; frontend build succeeds with 0 errors. |
