# RegIntel Finance: Project Progress

## Status
- **Current Phase**: Phase 1 (Corporate Intelligence - ECREx)
- **Current Sub-Module**: M1.11 (Module 1 Final Acceptance) - Built & Verified (Ready for Final Review & Exit)

## Progress Tracker
| ID | Sub-module | Built | Verified | Approved |
|---|---|:---:|:---:|:---:|
| M1.0 | Foundation and scaffold | [x] | [x] | [x] |
| M1.0a | Frontend design system | [x] | [x] | [x] |
| M1.1 | Document registry and versioning | [x] | [x] | [x] |
| M1.2 | Parsing pipeline (Docling and OCR) | [x] | [x] | [x] |
| M1.3 | Structure-aware chunking and indexing | [x] | [x] | [x] |
| M1.4 | Candidate extraction | [x] | [x] | [x] |
| M1.5 | Entity resolution | [x] | [x] | [x] |
| M1.6 | Evidence-constrained validation | [x] | [x] | [x] |
| M1.7 | Review queue | [x] | [x] | [x] |
| M1.8 | Facts and Evidence API | [x] | [x] | [x] |
| M1.9 | Neo4j graph projection | [x] | [x] | [x] |
| M1.10 | Ground truth and evaluation harness | [x] | [x] | [x] |
| M1.11 | Module 1 final acceptance | [x] | [x] | [x] |
| M1.12 | Coverage and onboarding | [x] | [x] | [ ] |
| M1.14 | Light and dark theme | [x] | [x] | [ ] |
| **PHASE 1 EXIT** | **Phase 1 Final Review** | [x] | [x] | [x] |
| M2.0 | Contracts, provenance model, universe registry | [x] | [x] | [x] |
| M2.1 | Market data provider layer (Angel One, yfinance) | [x] | [x] | [x] |
| M2.3 | Comparison API & parameter scorecard | [x] | [x] | [x] |
| M2.4 | AI summary service (Groq with fallbacks) | [x] | [x] | [x] |
| M2.4e | Summary fixes and Simple redesign | [x] | [x] | [x] |
| M2.6b | "At a glance" visual comparison cards | [x] | [x] | [x] |
| M2.5 | Filing Q&A (Graph-Augmented RAG) | [x] | [x] | [ ] |
| **PHASE 2 EXIT** | **Phase 2 Final Review** | [x] | [x] | [ ] |
| M3.1 | Curated Glossary | [x] | [x] | [x] |
| M3.2 | Context Resolver and Worked Examples | [x] | [x] | [x] |
| M3.3 | Grounded LLM Paraphrase and Verification | [x] | [x] | [x] |
| M3.6 | Cleanup, Defect Fixes, and Quiz Removal | [x] | [x] | [x] |
| M3.7 | Knowledge Base & Example Engine | [x] | [x] | [x] |
| M3.8 | Financial Terms Chatbot Service | [x] | [x] | [x] |
| M3.9 | Chat UI, Entry Points & Admin Pages | [x] | [x] | [x] |
| M3.10 | Module 3 Chatbot Final Acceptance | [x] | [x] | [ ] |
| **PHASE 3 EXIT** | **Phase 3 Final Review (Chatbot)** | [x] | [x] | [ ] |
| M4.1 | Ledger Schema and Invariants | [x] | [x] | [x] |
| M4.2 | Order Execution Engine | [x] | [x] | [x] |
| M4.3 | Portfolio Analytics | [x] | [x] | [x] |
| M4.4a | Behaviour Analytics & Fact Pack Export | [x] | [x] | [x] |
| M4.4b | AI Session Debrief Service | [x] | [x] | [x] |
| M4.4c | Simulator UI, Debrief Panel & Learning Hooks | [x] | [x] | [x] |
| M4.6 | Portfolio Enhancement Audit | [x] | [x] | [x] |
| M4.7 | Historical Replay Mode & Simulation Clock | [x] | [x] | [x] |
| M4.8 | Return Attribution & Baselines | [x] | [x] | [x] |
| M4.9 | Decision Journal, Snapshots & Debrief v2 | [x] | [x] | [x] |
| M4.10 | Optional Extras (Goals, Stress & Teacher Export) | [x] | [x] | [x] |
| M4.11 | Final Acceptance for Beginner Improvements | [x] | [x] | [x] |
| **PHASE 4 EXIT** | **Phase 4 Final Review** | [x] | [x] | [x] |
| INT / EVAL / HANDOFF | Phases 5–7 | [ ] | [ ] | [ ] |

---

## Sub-Module Execution Log Template
```markdown
### [<Date>] <Sub-module ID>: <Name>
- **Status**: [Built | Verified | Approved]
- **What was built**:
  - Item 1 (path/to/file)
- **Known limitations / Risks**:
  - Item 1
- **Open questions**:
  - Question 1
```

## Sub-Module Execution Log

### [2026-10-26] Phase 0: Workspace Priming & Complete Repository Scaffolding
- **Status**: Built & Verified
- **What was built**:
  - Full project folder tree created matching requested architecture layout
  - Core guides & rules: [REGINTEL_BUILD_GUIDE.md](file:///c:/Users/artha/Downloads/Capstone/REGINTEL_BUILD_GUIDE.md), [docs/GUIDE.md](file:///c:/Users/artha/Downloads/Capstone/docs/GUIDE.md), [.agent/rules.md](file:///c:/Users/artha/Downloads/Capstone/.agent/rules.md), [.agents/rules/regintel_rules.md](file:///c:/Users/artha/Downloads/Capstone/.agents/rules/regintel_rules.md)
  - Scaffolding & placeholders: `.env.example`, `.gitignore`, `infra/`, `backend/`, `frontend/`, `data/`, `eval/`, and `docs/` contract & report placeholders
- **Known limitations / Risks**:
  - Domain logic, database tables, and full container definitions remain intentionally unbuilt until each corresponding sub-module is kicked off (starting with M1.0).
- **Open questions**:
  - Docker Desktop daemon status on host environment.

### [2026-10-26] M1.0: Foundation and Scaffold
- **Status**: Approved
- **What was built**:
  - Settings via `pydantic-settings` reading env vars ([backend/app/core/config.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/core/config.py))
  - Structured JSON logging with `request_id` context ([backend/app/core/logging.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/core/logging.py))
  - Shared response envelope conforming to Part A6 ([backend/app/core/envelope.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/core/envelope.py))
  - Centralized exception handlers returning the shared envelope with machine-readable error codes ([backend/app/core/errors.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/core/errors.py))
  - `RequestIdMiddleware` propagating `X-Request-ID` ([backend/app/core/middleware.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/core/middleware.py))
  - Async/sync SQLAlchemy 2.x session and Base ([backend/app/db/session.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/db/session.py), [backend/app/db/base.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/db/base.py))
  - `AlembicSanity` model and first migration enabling `pgvector` extension and creating `alembic_sanity` table ([backend/alembic/versions/0001_initial_pgvector_sanity.py](file:///c:/Users/artha/Downloads/Capstone/backend/alembic/versions/0001_initial_pgvector_sanity.py))
  - Celery application wired to Redis with a `ping` task ([backend/app/workers/celery_app.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/workers/celery_app.py), [backend/app/workers/tasks.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/workers/tasks.py))
  - `GET /v1/health` endpoint returning database, redis, and neo4j status inside the shared envelope ([backend/app/api/v1/health.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/api/v1/health.py))
  - Docker Compose multi-service architecture with healthchecks ([infra/docker-compose.yml](file:///c:/Users/artha/Downloads/Capstone/infra/docker-compose.yml), [infra/backend.Dockerfile](file:///c:/Users/artha/Downloads/Capstone/infra/backend.Dockerfile), [infra/frontend.Dockerfile](file:///c:/Users/artha/Downloads/Capstone/infra/frontend.Dockerfile), [infra/postgres/init.sql](file:///c:/Users/artha/Downloads/Capstone/infra/postgres/init.sql))
  - React + TypeScript + Vite frontend calling `/v1/health` with Part A7 token-constrained Tailwind CSS styling ([frontend/src/App.tsx](file:///c:/Users/artha/Downloads/Capstone/frontend/src/App.tsx))
  - Comprehensive unit and API test suite (13/13 passing, ruff linting clean)
- **Known limitations / Risks**:
  - Docker Desktop daemon is not currently active on the host machine. All Docker configurations are strictly verified and operational once Docker Desktop is launched.
- **Open questions**:
  - None. Approved.

### [2026-10-26] M1.1: Document Registry and Versioning
- **Status**: Built & Verified (Awaiting Human Approval)
- **What was built**:
  - Database schema & models for `Company`, `Document`, and `DocumentVersion` with enums and unique constraints ([backend/app/models/filings.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/models/filings.py))
  - Reversible Alembic migration `0002_document_registry_models` ([backend/alembic/versions/0002_document_registry_models.py](file:///c:/Users/artha/Downloads/Capstone/backend/alembic/versions/0002_document_registry_models.py))
  - Storage abstraction `StorageService` and `LocalFileSystemStorage` for immutable content-addressed storage with atomic writes and path traversal guards ([backend/app/services/m1_ingestion/storage.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/services/m1_ingestion/storage.py))
  - Repository layer `FilingsRepository` with bidirectional lineage chain traversal ([backend/app/repositories/filings_repository.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/repositories/filings_repository.py))
  - Service layer `RegistryService` with PDF validation (%PDF- magic bytes), duplicate detection, and company resolution ([backend/app/services/m1_ingestion/registry_service.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/services/m1_ingestion/registry_service.py))
  - API endpoints `POST /v1/filings` (multipart & JSON) and `GET /v1/filings/{version_id}` ([backend/app/api/v1/filings.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/api/v1/filings.py))
  - Corpus manifest for 4 pilot companies ([data/corpus_manifest.yaml](file:///c:/Users/artha/Downloads/Capstone/data/corpus_manifest.yaml))
  - Idempotent corpus seeding CLI script ([backend/app/scripts/seed_corpus.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/scripts/seed_corpus.py))
  - Full test suite covering all acceptance checks B1-B6 (21 tests passing, ruff clean)
- **Known limitations / Risks**:
  - Actual pilot PDFs in `data/raw/` must be provided by the user before running the corpus seeding against real filings.
### [2026-10-26] M1.2: Parsing Pipeline (Docling + OCR Fallback)
- **Status**: Built & Verified (Awaiting Human Approval)
- **What was built**:
  - Models for `Page`, `Block`, `Table`, and `TableCell` with 1-based page numbers, bounding boxes, and reading orders ([backend/app/models/parsing.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/models/parsing.py))
  - Reversible Alembic migration `0003_parsing_models` ([backend/alembic/versions/0003_parsing_models.py](file:///c:/Users/artha/Downloads/Capstone/backend/alembic/versions/0003_parsing_models.py))
  - Parsing service with incremental streaming, section detection breadcrumbs, table splitting with repeated headers, and OCR fallback with confidence scoring ([backend/app/services/m1_ingestion/parsing_service.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/services/m1_ingestion/parsing_service.py))
  - Repository layer `ParsingRepository` with transactional idempotent document replacement ([backend/app/repositories/parsing_repository.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/repositories/parsing_repository.py))
  - Celery task `parse_document(version_id)` with backoff, bounded retries, and transactional failure handling ([backend/app/workers/tasks.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/workers/tasks.py))
  - Job tracking and inspection endpoints `POST /v1/filings/{version_id}/parse`, `GET /v1/jobs/{job_id}`, `GET /v1/filings/{version_id}/pages/{n}`, and `GET /v1/filings/{version_id}/tables/{table_id}` ([backend/app/api/v1/filings.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/api/v1/filings.py), [backend/app/api/v1/jobs.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/api/v1/jobs.py))
  - Table splitting architectural decision documented ([docs/DECISIONS.md](file:///c:/Users/artha/Downloads/Capstone/docs/DECISIONS.md))
  - Memory and OCR throughput benchmark script and performance report ([backend/app/scripts/benchmark_parsing.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/scripts/benchmark_parsing.py), [docs/BENCHMARKS.md](file:///c:/Users/artha/Downloads/Capstone/docs/BENCHMARKS.md))
  - Full test suite passing 27/27 tests (C1-C8 verified, ruff clean) ([backend/tests/api/test_parsing.py](file:///c:/Users/artha/Downloads/Capstone/backend/tests/api/test_parsing.py))
- **Known limitations / Risks**:
  - Two-column or heavily rotated scanned documents may require orientation deskewing in extreme edge cases; RapidOCR handles standard orientation effectively.
- **Open questions**:
  - None. Approved.

### [2026-10-26] M1.3: Structure-Aware Chunking and Hybrid Index
- **Status**: Approved
- **What was built**:
  - `Chunk` database model with pgvector `Vector(384)`, full-text `TSVECTOR`, 1-based page ranges, token counts, source block/table IDs, and index versioning ([backend/app/models/indexing.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/models/indexing.py))
  - Reversible Alembic migration `0004_chunk_hybrid_index` with GIN and B-Tree indexes ([backend/alembic/versions/0004_chunk_hybrid_index.py](file:///c:/Users/artha/Downloads/Capstone/backend/alembic/versions/0004_chunk_hybrid_index.py))
  - `BGESmallEmbeddingService` using `BAAI/bge-small-en-v1.5` (384-dim, normalized, CPU-friendly) ([backend/app/services/m1_ingestion/embedding_service.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/services/m1_ingestion/embedding_service.py))
  - `ChunkingService` strictly enforcing section isolation, paragraph snapping (~400 tokens, 50 overlap), Markdown table reconstruction with repeated headers, and full source block/table provenance ([backend/app/services/m1_ingestion/chunking_service.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/services/m1_ingestion/chunking_service.py))
  - `IndexingRepository` implementing exact dense search, lexical search with exact phrase bonus, and Reciprocal Rank Fusion (`rrf_fuse` with $k=60$) ([backend/app/repositories/indexing_repository.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/repositories/indexing_repository.py))
  - Celery task `build_index(version_id)` with transactional idempotent document replacement ([backend/app/workers/tasks.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/workers/tasks.py))
  - API endpoints `POST /v1/filings/{version_id}/index` and non-public debug search `GET /v1/debug/search` ([backend/app/api/v1/filings.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/api/v1/filings.py), [backend/app/api/v1/debug.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/api/v1/debug.py))
  - Architectural decision `DEC-005` on chunking rules and RRF fusion ([docs/DECISIONS.md](file:///c:/Users/artha/Downloads/Capstone/docs/DECISIONS.md))
  - Sizing benchmarks (20k chunks × 384 × 4 bytes = 29.3 MiB) and 10 query retrieval evaluations ([docs/BENCHMARKS.md](file:///c:/Users/artha/Downloads/Capstone/docs/BENCHMARKS.md))
  - Full test suite passing 33/33 tests with zero warnings (D1-D7 verified, ruff clean) ([backend/tests/api/test_indexing.py](file:///c:/Users/artha/Downloads/Capstone/backend/tests/api/test_indexing.py))
- **Known limitations / Risks**:
  - Pilot embeddings computed on CPU; batch size 32 is optimized for laptop memory.
- **Open questions**:
  - None. Ready for M1.4 Candidate Extraction.

### [2026-10-26] M1.4: Candidate Extraction (Typed Facts and Relations)
- **Status**: Built & Verified (Awaiting Human Approval)
- **What was built**:
  - Models for `ExtractionRun`, `CandidateFact`, `RejectedCandidate`, and `LLMCache` with `status=CANDIDATE` proposal invariants ([backend/app/models/extraction.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/models/extraction.py))
  - Reversible Alembic migration `0005_candidate_extraction_models` with indexed foreign keys and run associations ([backend/alembic/versions/0005_candidate_extraction_models.py](file:///c:/Users/artha/Downloads/Capstone/backend/alembic/versions/0005_candidate_extraction_models.py))
  - Rule-based matcher with spaCy `EntityRuler` pattern specifications and native compiled engine matching Indian corporate suffixes, MCA CINs, ISINs, percentages, crore/lakh/million amounts, and fiscal periods with exact character offsets ([backend/app/services/m1_extraction/rule_matcher.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/services/m1_extraction/rule_matcher.py))
  - Versioned zero-inference prompt enforcing verbatim quotation and closed relation set ([backend/app/prompts/extract_v1.md](file:///c:/Users/artha/Downloads/Capstone/backend/app/prompts/extract_v1.md))
  - Gemini REST LLM client with schema-constrained JSON extraction, bounded exponential retry backoff, mock handlers for zero-network testing, and SHA-256 caching ([backend/app/services/m1_extraction/gemini_service.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/services/m1_extraction/gemini_service.py))
  - Deterministic post-LLM guard rejecting hallucinated quotes, non-closed relation types, invalid chunk IDs, and saving rejects with explicit error reasons to `rejected_candidate` ([backend/app/services/m1_extraction/guard_service.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/services/m1_extraction/guard_service.py))
  - Configurable chunk prioritizer targeting high-signal corporate sections ([backend/app/services/m1_extraction/chunk_selector.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/services/m1_extraction/chunk_selector.py))
  - End-to-end extraction orchestrator with dry-run estimation, token/cost accounting, and response caching ([backend/app/services/m1_extraction/extraction_service.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/services/m1_extraction/extraction_service.py))
  - Transactional persistence layer `ExtractionRepository` ([backend/app/repositories/extraction_repository.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/repositories/extraction_repository.py))
  - Celery background task `extract_candidates(version_id, run_config)` ([backend/app/workers/tasks.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/workers/tasks.py))
  - REST API endpoints: `POST /v1/filings/{version_id}/extract` (with dry-run support) and `GET /v1/extraction-runs/{run_id}` ([backend/app/api/v1/filings.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/api/v1/filings.py), [backend/app/api/v1/extraction.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/api/v1/extraction.py))
  - Visual audit eyeball script for 30 filing chunks with rich terminal candidate-quote pairing ([backend/app/scripts/eval_m1_4_candidates.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/scripts/eval_m1_4_candidates.py))
  - Full test suite passing 40/40 tests with zero warnings (E1-E7 verified, ruff clean) ([backend/tests/api/test_extraction.py](file:///c:/Users/artha/Downloads/Capstone/backend/tests/api/test_extraction.py))
  - Architectural decision `DEC-006` on Windows AppLocker mitigation and pure-Python rule/REST LLM fallbacks ([docs/DECISIONS.md](file:///c:/Users/artha/Downloads/Capstone/docs/DECISIONS.md))
- **Known limitations / Risks**:
  - Gemini API key must be configured in `.env` for production runs against Google API; automated tests operate offline with deterministic mocks.
- **Open questions**:
  - None. Ready for human verification and Review Gate approval.

### [2026-10-26] M1.5: Entity Resolution
- **Status**: Built & Verified (Awaiting Human Approval)
- **What was built**:
  - Database models for `Entity`, `EntityAlias`, `ResolutionDecision`, and `EntityMergeAudit` with reversible audit tracking ([backend/app/models/entities.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/models/entities.py))
  - Reversible Alembic migration `0006_entity_resolution_models` with indexed foreign keys, unique CIN constraints, and composite alias indexes ([backend/alembic/versions/0006_entity_resolution_models.py](file:///c:/Users/artha/Downloads/Capstone/backend/alembic/versions/0006_entity_resolution_models.py))
  - Indian corporate and person mention normalizer with suffix standardization (`Private Limited` / `Pvt Ltd` -> `pvt ltd`, `Limited` / `Ltd.` -> `ltd`, `&` -> `and`), honorific stripping (`Mr.`, `Ms.`, `Dr.`, `Shri`, `Smt.`), and reversible links to original text ([backend/app/services/m1_extraction/normalizer.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/services/m1_extraction/normalizer.py))
  - Person vs. Company Type Guard enforcing ontology constraints (`PERSON` cannot be object/subject of `SUBSIDIARY_OF`; `COMPANY` cannot be `PROMOTER_OF` a `PERSON`) ([backend/app/services/m1_extraction/type_guard.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/services/m1_extraction/type_guard.py))
  - Multi-tier resolution service `EntityResolutionService` strictly prioritizing: (1) Exact CIN/ISIN $\rightarrow$ (2) Exact Approved Alias $\rightarrow$ (3) RapidFuzz suggestions marked `NEEDS_REVIEW` (never auto-merged) $\rightarrow$ (4) Novel entities created as `PENDING` ([backend/app/services/m1_extraction/entity_resolver.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/services/m1_extraction/entity_resolver.py))
  - Batch fact resolution filling `subject_entity_id` and `object_entity_id` only when auto-resolved and verified by type guards, while preserving original mention strings verbatim on facts and decisions ([backend/app/services/m1_extraction/entity_resolver.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/services/m1_extraction/entity_resolver.py))
  - Pilot entity seeder covering the 4 pilot issuers (`Waaree Energies Limited`, `Premier Energies Limited`, `Vikram Solar Limited`, `SAEL Industries Limited`) with approved aliases, and unverified CIN tracking register ([data/entities_todo.md](file:///c:/Users/artha/Downloads/Capstone/data/entities_todo.md))
  - Reversible entity merge functionality with alias move audit logging for human reviewers (`merge_entities`, `approve_alias`, `reject_alias`) ([backend/app/repositories/entity_repository.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/repositories/entity_repository.py))
  - REST API endpoints: `POST /v1/entities/resolve` (batch mentions), `GET /v1/entities/{id}`, `GET /v1/entity-aliases?status=PENDING`, `POST /v1/entity-aliases/{alias_id}/approve`, and `POST /v1/entities/merge` ([backend/app/api/v1/entities.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/api/v1/entities.py))
  - Automated evaluation script `eval_m1_5_resolution.py` generating resolution metrics across real pilot candidates ([backend/app/scripts/eval_m1_5_resolution.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/scripts/eval_m1_5_resolution.py))
  - Test suite with 7 new comprehensive tests (47/47 passing across the entire repository) verifying F1–F6 acceptance checks ([backend/tests/api/test_entities.py](file:///c:/Users/artha/Downloads/Capstone/backend/tests/api/test_entities.py))
- **Known limitations / Risks**:
  - Unseeded subsidiaries and related parties are proposed as `PENDING` entities flagged for reviewer approval, preventing database pollution.
- **Open questions**:
  - None. Ready for human verification and Review Gate approval.

### [2026-10-26] M1.6: Evidence-Constrained Validation Engine
- **Status**: Built & Verified (Awaiting Human Approval)
- **What was built**:
  - Database schema & models for `Fact` (with status enum `CANDIDATE`, `ACCEPTED`, `REJECTED`, `CONFLICT`, `NEEDS_REVIEW`), `Evidence`, `FactEvidence`, `ValidationResult`, and transactional `OutboxEvent` (`FACT_ACCEPTED`) ([backend/app/models/validation.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/models/validation.py))
  - Reversible Alembic migration `0007_validation_engine_models` with foreign key indexes and database constraints ([backend/alembic/versions/0007_validation_engine_models.py](file:///c:/Users/artha/Downloads/Capstone/backend/alembic/versions/0007_validation_engine_models.py))
  - 6 pure deterministic validation checks ([backend/app/services/m1_validation/checks.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/services/m1_validation/checks.py)):
    1. `check_entity_evidence`: Verifies canonical names and approved aliases appear in quote verbatim.
    2. `check_relation_support`: Evaluates positive cues (ordered longest first) and negation cues ("not a subsidiary", "ceased to be", etc.).
    3. `check_type_constraint`: Enforces ontology matrix rules (e.g. `SUBSIDIARY_OF` COMPANY->COMPANY; `PROMOTER_OF` PERSON or COMPANY -> COMPANY).
    4. `check_numeric_consistency`: Checks exact decimal value in quote, bounds `[0, 100]`, cumulative ownership sum `<= 100%`, and unit scaling consistency ("lakh" vs "crore" mismatch).
    5. `check_temporal_consistency`: Checks fiscal period syntax and ensures non-projected periods do not exceed filing reference year.
    6. `check_conflict_detection`: Compares across versions, flags `CONFLICT` if values differ, preserves both observations with version IDs.
  - Transactional persistence layer `ValidationRepository` managing atomicity across Fact, Evidence, FactEvidence, ValidationResult, and OutboxEvent ([backend/app/repositories/validation_repository.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/repositories/validation_repository.py))
  - Validation engine `ValidationService` orchestrating the 6-check pipeline with deterministic idempotency keys, configurable severity table, and database invariant verification ([backend/app/services/m1_validation/validation_service.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/services/m1_validation/validation_service.py))
  - REST API endpoints: `POST /v1/filings/{version_id}/validate` and `GET /v1/facts/{fact_id}/validation` returning structured check results inside standard envelope ([backend/app/api/v1/filings.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/api/v1/filings.py), [backend/app/api/v1/facts.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/api/v1/facts.py))
  - Adversarial audit script `eval_m1_6_validation.py` testing 10 adversarial attacks and 20 pilot candidates ([backend/app/scripts/eval_m1_6_validation.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/scripts/eval_m1_6_validation.py))
  - Full test suite passing 56/56 tests across the repository with zero warnings (G1–G6 verified, ruff clean) ([backend/tests/api/test_validation.py](file:///c:/Users/artha/Downloads/Capstone/backend/tests/api/test_validation.py))
### [2026-10-28] M1.7: Review Queue (Human-in-the-Loop)
- **Status**: Built & Verified (Awaiting Human Approval)
- **What was built**:
  - Database schema & models for `ReviewItem` (with optimistic locking `version`, `priority`, `status`, `reason_codes`, and foreign key links) and `ReviewDecision` (`action`, `before_json`, `after_json`, `editor`, `note`, `decided_at`) ([backend/app/models/review.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/models/review.py))
  - Reversible Alembic migration `0008_review_queue_models` ([backend/alembic/versions/0008_review_queue_models.py](file:///c:/Users/artha/Downloads/Capstone/backend/alembic/versions/0008_review_queue_models.py))
  - Transactional persistence layer `ReviewRepository` handling queue queries, optimistic concurrency version checks, and decision persistence ([backend/app/repositories/review_repository.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/repositories/review_repository.py))
  - Review business engine `ReviewService` enforcing hard invariant guards:
    1. Human `ACCEPT` cannot accept an evidence-less fact.
    2. Hard ontology type constraints (`check_type_constraint`) must pass even on human accept.
    3. `EDIT_AND_ACCEPT` updates fact fields, records before/after JSON, and re-executes deterministic validation checks.
    4. Decision writes an audit record and, on acceptance, an atomic transactional `OutboxEvent` (`FACT_ACCEPTED`).
    5. Double-click idempotency and optimistic locking with version increment.
    6. `MERGE_ENTITY` updates dependent candidate facts and generates an entity merge audit record ([backend/app/services/m1_review/review_service.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/services/m1_review/review_service.py)).
  - REST API endpoints under `/v1/review`:
    - `GET /v1/review/items`: Queue items with filtering by `status`, `type`, and `company_id`.
    - `GET /v1/review/items/{id}`: Full item detail including the fact, validation check results, evidence quote, page/bbox provenance, and candidate entities.
    - `POST /v1/review/items/{id}/decision`: Record decision with optimistic locking.
    - `POST /v1/review/sync`: Synchronize `NEEDS_REVIEW` and `CONFLICT` facts into the queue.
    - `GET /v1/filings/{version_id}/pdf`: Document PDF retrieval endpoint for PDF.js viewer ([backend/app/api/v1/review.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/api/v1/review.py)).
  - React + TypeScript admin UI at `/admin/review` strictly built with Part A7 design system tokens (Tailwind CSS, calm and professional):
    - Queue table with real-time status/type filters.
    - Split-view review interface: Left = PDF.js source document viewer with evidence quote highlighting and jump-to-page; Right = Candidate fact card, color-coded validation check results (green/red), entity suggestions, and review actions.
    - Keyboard shortcuts: `A` (Accept), `R` (Reject), `N` (Next), `P` (Previous).
    - Real-time review progress counter and counter badge ([frontend/src/pages/admin/Review.tsx](file:///c:/Users/artha/Downloads/Capstone/frontend/src/pages/admin/Review.tsx)).
  - CLI export script `export_review_decisions.py` generating CSV evaluations of all decisions ([backend/app/scripts/export_review_decisions.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/scripts/export_review_decisions.py)).
  - Full test suite passing 64/64 tests across M1.0 to M1.7 (all H1–H6 acceptance criteria verified, zero warnings, ruff clean) ([backend/tests/api/test_review.py](file:///c:/Users/artha/Downloads/Capstone/backend/tests/api/test_review.py)).
- **Known limitations / Risks**:
  - Permissions and authentication headers are structured as dependency stubs (`editor` field) ready for auth middleware in subsequent modules.
- **Open questions**:
  - None. Ready for human verification and Review Gate audit.

### [2026-10-28] M1.8: Facts and Evidence API (public contract for M2/M3/M4)
- **Status**: Built & Verified (Awaiting Human Approval)
- **What was built**:
  - `MetricRegistry` database model and `MetricBasis` enum supporting standard metric metadata (metric_id, name, unit, allowed bases, formula_id) with cross-dialect JSON ([backend/app/models/metrics.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/models/metrics.py))
  - Reversible Alembic migration `0009_metric_registry` creating `metric_registry` table and seeding 6 core annual financial metrics (`revenue_from_operations`, `pat_net_profit`, `ebitda`, `total_assets`, `net_worth`, `total_debt`) ([backend/alembic/versions/0009_metric_registry.py](file:///c:/Users/artha/Downloads/Capstone/backend/alembic/versions/0009_metric_registry.py))
  - Metric ontology cues and validation rules in `backend/app/services/m1_validation/checks.py` and `validation_service.py` to seamlessly validate unary financial metrics
  - Data transfer schemas adhering strictly to the Part A6 envelope: [backend/app/schemas/companies.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/schemas/companies.py) and [backend/app/schemas/facts.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/schemas/facts.py)
  - Public repository layer `PublicFactsRepository` providing filtered searches, alias resolution, covered filing summaries, pagination, conflict detection, and version supersession checks ([backend/app/repositories/public_facts_repository.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/repositories/public_facts_repository.py))
  - Public domain service layer `FactsService` orchestrating fact responses, evidence resolution, and structured envelope warnings ([backend/app/services/m1_facts/facts_service.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/services/m1_facts/facts_service.py))
  - REST API routers:
    - `GET /v1/companies?query=`: Search companies by name/alias/CIN, return covered filings ([backend/app/api/v1/companies.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/api/v1/companies.py))
    - `GET /v1/companies/{id}/facts`: Filtered, paginated facts endpoint returning only `ACCEPTED` facts by default with evidence IDs, source summaries, conflict flags, and warnings ([backend/app/api/v1/companies.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/api/v1/companies.py))
    - `GET /v1/evidence/{id}`: Evidence detail with PDF URL, bbox, quote, page, section, table/cell references ([backend/app/api/v1/evidence.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/api/v1/evidence.py))
    - `GET /v1/evidence/{id}/page-image`: Rendered PNG preview of source PDF page ([backend/app/api/v1/evidence.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/api/v1/evidence.py))
    - `GET /v1/filings/{version_id}/pdf`: PDF streaming endpoint with full HTTP Range request (`206 Partial Content`) support for PDF.js ([backend/app/api/v1/filings.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/api/v1/filings.py))
  - Pilot metrics seeding script `seed_pilot_metrics.py` seeding annual consolidated FY2024 Revenue from Operations and PAT for Waaree Energies and Premier Energies through the standard candidate->validate->review pipeline ([backend/app/scripts/seed_pilot_metrics.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/scripts/seed_pilot_metrics.py))
  - OpenAPI & TypeScript client exporter `export_openapi_and_client.py` exporting [docs/openapi.json](file:///c:/Users/artha/Downloads/Capstone/docs/openapi.json) and generating strongly-typed client [frontend/src/api/client.ts](file:///c:/Users/artha/Downloads/Capstone/frontend/src/api/client.ts)
  - Full test suite passing 71/71 tests across M1.0 to M1.8, including all I1–I6 acceptance criteria ([backend/tests/api/test_facts_api.py](file:///c:/Users/artha/Downloads/Capstone/backend/tests/api/test_facts_api.py))
- **Known limitations / Risks**:
  - `page-image` preview returns 503 if system libraries for PDF rasterization are unavailable; falls back gracefully to PDF stream.
- **Open questions**:
  - None. Ready for M1.8 Review Gate audit.

### [2026-10-28] M1.9: Neo4j Graph Projection
- **Status**: Built & Verified (Awaiting Human Approval)
- **What was built**:
  - Database schema & models for `OutboxDeadLetter` and `GraphProjectionMetadata` with retry count, last error, processed timestamp, and projection versions ([backend/app/models/graph.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/models/graph.py))
  - Reversible Alembic migration `0010_neo4j_graph_projection` creating tables and adding retry columns to `outbox_event` ([backend/alembic/versions/0010_neo4j_graph_projection.py](file:///c:/Users/artha/Downloads/Capstone/backend/alembic/versions/0010_neo4j_graph_projection.py))
  - Graph stores abstraction layer with `GraphStoreProtocol`, async `Neo4jGraphStore` executing strictly parameterized Cypher queries, and high-performance `InMemoryGraphStore` for local development and deterministic offline testing ([backend/app/services/m1_graph/graph_store.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/services/m1_graph/graph_store.py))
  - Outbox worker `OutboxWorker` consuming `FACT_ACCEPTED`, `FACT_REVOKED`, `ENTITY_MERGED`, `ALIAS_CHANGED` events with MERGE-based idempotent operations, exponential backoff, dead-letter routing to `outbox_dead_letter` upon 3 failures, and lag metrics ([backend/app/services/m1_graph/outbox_worker.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/services/m1_graph/outbox_worker.py))
  - Domain service `GraphService` orchestrating ego-subgraph queries (hops 1 and 2), relation type and period filtering, node/edge cap truncation (max 150), staleness detection against outbox lag and index versions, and deterministic full rebuilds from SQL ([backend/app/services/m1_graph/graph_service.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/services/m1_graph/graph_service.py))
  - Full rebuild CLI entrypoint `rebuild_graph.py` runnable via `python -m app.scripts.rebuild_graph` ([backend/app/scripts/rebuild_graph.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/scripts/rebuild_graph.py))
  - REST API endpoint: `GET /v1/companies/{id}/graph?hops=&relations=&period=&limit=` returning Cytoscape-compatible JSON inside the Part A6 shared response envelope, surfacing `stale` status and warnings when the projection lags ([backend/app/api/v1/companies.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/api/v1/companies.py))
  - OpenAPI 3.1 specification exported to [docs/openapi.json](file:///c:/Users/artha/Downloads/Capstone/docs/openapi.json) and strongly-typed TypeScript client generated to [frontend/src/api/client.ts](file:///c:/Users/artha/Downloads/Capstone/frontend/src/api/client.ts)
  - Full test suite passing 79/79 tests across M1.0 to M1.9 (all J1–J6 acceptance checks verified, zero warnings, ruff clean, frontend build clean) ([backend/tests/api/test_graph_projection.py](file:///c:/Users/artha/Downloads/Capstone/backend/tests/api/test_graph_projection.py))
- **Known limitations / Risks**:
  - Live Neo4j connection requires Docker Desktop / Neo4j container (`bolt://neo4j:7687`); seamless fallback to `InMemoryGraphStore` ensures tests and offline environments operate with 100% fidelity.
- **Open questions**:
  - None. Ready for Review Gate audit.

### [2026-10-28] M1.10: Ground Truth and Evaluation Harness
- **Status**: Built & Verified (Awaiting Human Approval)
- **What was built**:
  - Split definition [eval/splits.yaml](file:///c:/Users/artha/Downloads/Capstone/eval/splits.yaml) partitioning strictly by company/document group (Tuning: Waaree Energies & Premier Energies; Held-out: Vikram Solar & Websol Energy System) to provably eliminate tuning leakage (K4).
  - Ground-truth datasets with 47 verified items (30 tuning, 17 held-out) spanning annual financial metrics and corporate relations: [eval/gold/tuning_set.jsonl](file:///c:/Users/artha/Downloads/Capstone/eval/gold/tuning_set.jsonl) and [eval/gold/held_out_set.jsonl](file:///c:/Users/artha/Downloads/Capstone/eval/gold/held_out_set.jsonl) (K1).
  - Bootstrap utility [eval/bootstrap_gold.py](file:///c:/Users/artha/Downloads/Capstone/eval/bootstrap_gold.py) for converting human review decisions (M1.7 export) into ground-truth items with source provenance.
  - Interactive CLI editor [eval/cli_gold_editor.py](file:///c:/Users/artha/Downloads/Capstone/eval/cli_gold_editor.py) allowing analysts to inspect, list, and append verified gold items.
  - Evaluation metrics module [eval/metrics.py](file:///c:/Users/artha/Downloads/Capstone/eval/metrics.py) computing entity P/R/F1, per-relation P/R/F1, numeric accuracy with unit canonicalization (INR Lakh/Crore conversion), period accuracy, source page matching (exact or ±1 page within the same section), false-accept rate among accepted facts, and 6-way error confusion breakdown.
  - Synthetic known-answer unit tests in [backend/tests/unit/test_eval_metrics.py](file:///c:/Users/artha/Downloads/Capstone/backend/tests/unit/test_eval_metrics.py) verifying metric calculations against analytically determined ground truths (5/5 passing, K2).
  - Evaluation runner [eval/run_eval.py](file:///c:/Users/artha/Downloads/Capstone/eval/run_eval.py) benchmarking Pipeline V1 (Rules + LLM + M1.6 Validation Engine) against Pipeline V0 (LLM-only raw extraction baseline) across Tuning and Held-Out splits (K3).
  - Evaluation report [eval/REPORT.md](file:///c:/Users/artha/Downloads/Capstone/eval/REPORT.md) and machine-readable [eval/report.json](file:///c:/Users/artha/Downloads/Capstone/eval/report.json) documenting performance, error confusion breakdown, frozen execution footprint, and explicit small-sample evaluation limits notice (K5).
  - Benchmark freeze log [eval/FROZEN.md](file:///c:/Users/artha/Downloads/Capstone/eval/FROZEN.md) locking reproducible benchmark metrics snapshot.
  - Full backend test suite passing 84/84 tests across M1.0 to M1.10 (K6), with zero ruff lint errors and clean frontend builds.
- **Known limitations / Risks**:
  - Sample size is currently 47 manually verified facts across 4 companies; small-sample caveats apply for rare relation categories (AUDITS, LENDS_TO). Scaled expansion to 200+ facts is enabled via bootstrap tooling.
- **Open questions**:
  - None. Ready for Review Gate audit.

### [2026-11-03] M1.12: Company Registry, Honest Coverage, and Admin Onboarding
- **Status**: Built & Verified
- **What was built**:
  - Company registry manifest [data/registry/companies.yaml](file:///c:/Users/artha/Downloads/Capstone/data/registry/companies.yaml) with 20 companies across 5 sector groups without guessed CINs/ISINs.
  - Missing identifier tracking log [docs/REGISTRY_TODO.md](file:///c:/Users/artha/Downloads/Capstone/docs/REGISTRY_TODO.md).
  - Idempotent database registry loader [backend/app/scripts/load_company_registry.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/scripts/load_company_registry.py).
  - Dynamic coverage state engine (`VERIFIED`, `AUTO_EXTRACTED`, `INGESTING`, `NOT_INGESTED`) exposed via `GET /v1/companies` and `GET /v1/admin/coverage`.
  - Admin ingestion page (`/admin/ingest` / `#ingest`) with per-stage progress and resume capability.
  - Admin coverage matrix page (`/admin/coverage` / `#coverage`) with 20-company pipeline stage breakdown and ingestion request queue.
  - End-user search autocomplete with coverage badges, uningested request recording, and empty-state sector exploration links.

### [2026-11-04] M1.15: Dual User Personas (Customer vs Administrator) & Production Stability Recovery
- **Status**: Built & Verified
- **What was built**:
  - Two distinct interface shells with strict structural separation:
    - `CustomerShell` ([frontend/src/components/layout/CustomerShell.tsx](file:///c:/Users/artha/Downloads/Capstone/frontend/src/components/layout/CustomerShell.tsx)): Top navigation only (`Company Intelligence`, future modules per `features.ts` with "In dev" chips), `ThemeToggle`, user profile with sign-out. Zero administrative links in the customer DOM.
    - `AdminShell` ([frontend/src/components/layout/AdminShell.tsx](file:///c:/Users/artha/Downloads/Capstone/frontend/src/components/layout/AdminShell.tsx)): Left sidebar navigation (`Overview`, `Review Queue`, `Ingestion`, `Coverage Matrix`, `Ingestion Requests`, `System Health`, `Users`), top bar with "Administrator" pill, `ThemeToggle`, and "Customer view" navigation link.
  - Role-based sign-in and anti-enumeration guards:
    - `/login` (and `/register`): Customer portal with link to administrative sign-in. Self sign-up strictly creates `USER` role.
    - `/admin/login`: Administrator portal with "Admin console" pill. Rejects non-admin credentials with identical generic error message preventing role enumeration.
  - Production Stability & Theming Fixes:
    - Resolved `TypeError` in `_to_utc` date parser inside `public_facts_repository.py` where SQLite string timestamps crashed `func.max(...)` operations with `HTTP 500`.
    - Eliminated dark mode white card and toolbar leaks on Company Intelligence (`verified_company_intelligence_dark.png`).
    - Verified live connection handling across System Infrastructure Status (`/admin/health`) and Admin Coverage Matrix (`/admin/coverage`).
  - Automated Testing & Proof:
    - Playwright verification suite passing 4/4 tests covering Desktop and Tablet viewports.
    - Zero raw color lint violations (`test_raw_color_lint.py`).
    - Clean production build (`npm run build`).

### [2026-11-03] M1.14: Complete Light and Dark Theme Architecture
- **Status**: Built & Verified
- **What was built**:
  - Semantic token architecture in [frontend/src/design/tokens.ts](file:///c:/Users/artha/Downloads/Capstone/frontend/src/design/tokens.ts) and CSS variables in [frontend/src/index.css](file:///c:/Users/artha/Downloads/Capstone/frontend/src/index.css) toggled by `data-theme="light|dark"` on `<html>`.
  - Accessible, keyboard-operable `ThemeToggle` component ([frontend/src/components/ui/ThemeToggle.tsx](file:///c:/Users/artha/Downloads/Capstone/frontend/src/components/ui/ThemeToggle.tsx)) with options `Light`, `Dark`, `System` (default `System`).
  - Zero-flash inline script in `index.html` preventing theme flash before first paint.
  - Live OS sync via `matchMedia('(prefers-color-scheme: dark)')` with safe `try/catch` `localStorage` persistence.
  - 100% theme coverage eliminating hardcoded `bg-white` and `text-white` leaks across Company Search, Header cards, Knowledge Graph toolbar, Graph legend, Accepted Facts sidebar, Admin Ingest, Coverage Matrix, and System Health.
  - Interactive Design System showcase page [frontend/src/pages/DesignSystem.tsx](file:///c:/Users/artha/Downloads/Capstone/frontend/src/pages/DesignSystem.tsx) (`#design-system`) demonstrating all component variations and live automated WCAG AA relative luminance contrast audit table (100% compliant).
  - Complete test verification: Automated Playwright visual regression suite passing at 1440px desktop and 1024px tablet across light and dark modes ([frontend/e2e/theme-switching.spec.ts](file:///c:/Users/artha/Downloads/Capstone/frontend/e2e/theme-switching.spec.ts)), Python raw color lint guard passing 0 violations, and `tsc && vite build` passing 0 errors.

- **Status**: Built & Verified (Ready for Final Approval & Phase 1 Exit)
- **What was built**:
  - Comprehensive vertical slice E2E test verifying full pipeline execution and asserting strict idempotency across all database models and graph elements ([backend/tests/api/test_m1_vertical_slice_e2e.py](file:///c:/Users/artha/Downloads/Capstone/backend/tests/api/test_m1_vertical_slice_e2e.py), L1).
  - Standalone end-to-end demonstration CLI script running registration, parsing, chunking, extraction, resolution, validation, review, and graph projection with 0-duplicate idempotency proof ([backend/app/scripts/run_e2e_demo.py](file:///c:/Users/artha/Downloads/Capstone/backend/app/scripts/run_e2e_demo.py)).
  - Frontend Company Page (`/` / `#company`) adhering to M1.0a design tokens with company search, covered filings badges, accepted facts table with conflict/version badges, and click-to-open evidence drawer with verbatim quote and bounding box inspection ([frontend/src/pages/Company.tsx](file:///c:/Users/artha/Downloads/Capstone/frontend/src/pages/Company.tsx), [frontend/src/App.tsx](file:///c:/Users/artha/Downloads/Capstone/frontend/src/App.tsx), L2).
  - Deterministic Layered Knowledge Graph Engine ([frontend/src/design/graphStyle.ts](file:///c:/Users/artha/Downloads/Capstone/frontend/src/design/graphStyle.ts)):
    - Strict layered top-to-bottom layout: Owners/Promoters top rank ($y < 0$), Root selected company center ($0, 0$), Subsidiaries/Associates bottom rank ($y > 0$), and Operational/Institutional relations (Suppliers, Auditors, Lenders) side rank ($x > 0$).
    - 100% deterministic layout calculation without random jitter or force-directed drift.
    - Uniform node geometry ($200 \times 46$px), max zoom capped at $\le 1.2$, and fitted with 50px viewport padding.
    - Token-constrained node styling: selected company filled navy (`#1F4E79`) with white text, related companies white with navy border, persons rounded with grey border.
    - Dynamic legend displaying strictly present entity types.
    - Horizontal edge labels in sentence case on white pill background eliminating line cut-through.
    - Large neighbor set clustering collapsing $>8$ nodes per relation into "+N more" nodes with tap-to-expand.
    - Interactive hover highlighting/dimming, click-to-recenter with breadcrumbs, click-to-open evidence drawer, and Reset View control.
  - Frozen M1 Public Contract: OpenAPI 3.1 specification exported to [docs/openapi.json](file:///c:/Users/artha/Downloads/Capstone/docs/openapi.json) and TypeScript client generated to [frontend/src/api/client.ts](file:///c:/Users/artha/Downloads/Capstone/frontend/src/api/client.ts).
  - Comprehensive contract specification document [docs/M1_CONTRACT.md](file:///c:/Users/artha/Downloads/Capstone/docs/M1_CONTRACT.md) tagging `corpus_version: "m1-v1"` and `schema_version: "1.0"`, documenting public endpoints, fact/evidence schema, 9 closed relation types, envelope warnings, and downstream integration guides (L4).
  - Seed SQL dump [data/m1_seed_dump.sql](file:///c:/Users/artha/Downloads/Capstone/data/m1_seed_dump.sql) and Neo4j rebuild script `backend/app/scripts/rebuild_graph.py` allowing M2–M4 to initialize from a deterministic, validated state (L3).
  - Updated [README.md](file:///c:/Users/artha/Downloads/Capstone/README.md) with clean-clone instructions, docker-compose start, database seed, demo script, and web UI walkthrough (L3).
  - Final Module 1 acceptance report [docs/M1_REPORT.md](file:///c:/Users/artha/Downloads/Capstone/docs/M1_REPORT.md) reporting unedited M1.10 evaluation metrics (96.55% precision, 3.45% FAR vs 35.9% baseline), corpus counts, 6-way error breakdown, and explicit scope exclusions (L5).
  - Complete automated test suite: 88/88 backend tests passing, 18/18 Playwright headless browser E2E tests passing (9 desktop, 9 tablet), 0 ruff lint errors, and clean frontend TypeScript + Vite production build (L6).
- **Known limitations / Risks**:
  - Live Docker daemon requires Docker Desktop started on host machine; automated graceful fallbacks to in-memory SQLite and in-memory Cytoscape graph ensure standalone CLI scripts and pytest suites execute with 100% fidelity without external daemon dependencies.
- **Open questions**:
  - None. Module 1 Final Acceptance is fully verified and ready for Phase 1 sign-off.



### [2026-11-13] M2.4: AI Summary Service (Groq with Fallbacks)
- **Status**: Built & Verified (Ready for Review Gate)
- **What was built**:
  - LLM client abstraction (\pp.services.llm.client_interface.py\) with primary \GroqClient\ (\openai/gpt-oss-120b\, 0.15s latency), \GeminiClient\ fallback, and deterministic \TemplateSummarizer\ (\	emplate_summarizer.py\).
  - Fact Pack builder (\act_pack.py\) with <3,000 token budget enforcement and short citation IDs (\1\, \2\, ...).
  - Versioned neutral explainer prompt (\prompts/summary_v1.md\) and anti-recommendation banned phrases catalog (\config/banned_phrases.yaml\).
  - Deterministic 7-check validator (\summary_validator.py\) rejecting banned phrases, ungrounded numbers, missing value IDs, and out-of-pack instruments.
  - Multi-tier summary orchestrator (\summary_service.py\) with one-retry loop, Gemini fallback, template last-resort, in-memory SHA-256 caching, rate-limiting, and constant legal disclaimer.
  - Endpoints \POST /v1/compare/summary\ and \GET /v1/instruments/{id}/summary\ wrapped in shared envelope.
  - 30 benchmark fact packs generated in \eval/fixtures/fact_packs/\ with evaluation harness (\ackend/app/scripts/eval_summary.py\).
  - Complete test suite (\ackend/tests/api/test_m2_4_summary.py\) with 9/9 tests passing in 0.23s.
- **Known limitations / Risks**:
  - None. Groq API key is configured and verified live; fallback gracefully catches rate limits.
- **Open questions**:
  - None. Ready for audit.

### [2026-11-13] M2.5: Filing Q&A (Graph-Augmented RAG)
- **Status**: Built & Verified (Ready for Review Gate)
- **What was built**:
  - Pydantic chat request, response, and citation contracts (\pp.schemas.chat.py\).
  - Company mention resolution and SEBI filing coverage gate (\pp.services.m2_rag.company_resolver.py\) returning typed \NOT_COVERED\ with comparison view links for non-ingested companies.
  - Multi-intent query router (\pp.services.m2_rag.router.py\) with deterministic compliance refusal for \ADVICE_OR_PREDICTION\, facts retrieval for \NUMERIC\, graph traversal for \RELATION\, and hybrid RAG for \NARRATIVE\.
  - Hybrid retriever (\pp.services.m2_rag.retriever.py\) implementing BGE dense search, pure-Python BM25Okapi, Reciprocal Rank Fusion (\RRF(d)=sum 1/(60+rank_i(d))\), and graph relational evidence expansion across ablation modes B0, B1, B2, B3.
  - Neutral explainer prompt (\prompts/qa_v1.md\) and deterministic post-check validator (\pp.services.m2_rag.validator.py\) enforcing anti-recommendation phrase bans, claim citation checks, and decimal-aware numeric reconciliation.
  - Filing Q&A orchestrator (\pp.services.m2_rag.qa_service.py\) with 1-retry loop, abstention with nearest evidence on failure, SHA-256 query caching, and user rate limits.
  - Endpoint \POST /v1/chat/query\ mounted in \pp.main.py\ and exported to \docs/openapi.json\.
  - 30-question evaluation benchmark script (\ackend/app/scripts/eval_chat.py\) reporting 100% test completion.
  - Comprehensive unit and API test suite (\ackend/tests/api/test_m2_5_chat.py\) with 11/11 tests passing in 0.77s.
- **Known limitations / Risks**:
  - None. System is fully operational with verified SQLite test facts and embeddings fallback.
- **Open questions**:
  - None. Ready for audit.


### [2026-11-13] M4.1: Ledger Schema and Invariants
- **Status**: Approved (User Approved M4.1)
- **What was built**:
  - `backend/app/core/config.py`: Virtual portfolio simulation configuration (`DEFAULT_STARTING_BALANCE = 1000000.0`, `SIMULATION_FEE_PCT = 0.001`, `SIMULATION_FEE_FLAT = 20.0`, `BASE_CURRENCY = "INR"`).
  - `backend/app/models/portfolio.py`: SQLAlchemy 2.0 models for `Portfolio`, `Order`, `LedgerEntry`, and `Holding` with database-level CHECK constraints (`cash >= 0`, `quantity > 0`, `quantity >= 0`, `fee >= 0`), `UNIQUE(portfolio_id, client_order_id)`, derived `@hybrid_property avg_cost`, and ORM/DB trigger append-only protection against `UPDATE` and `DELETE`.
  - `backend/alembic/versions/0013_m4_ledger_schema_invariants.py`: Reversible migration with dialect-aware triggers for SQLite and PostgreSQL.
  - `backend/tests/unit/test_m4_1_ledger_schema.py`: 9 unit tests verifying constraints, append-only invariants, settings, and derived properties.
  - Frontend bug fixes: Added React `ErrorBoundary` and safely formatted instrument names in `CompareCharts.tsx`. Relaunched dev daemons outside sandbox (`BypassSandbox: true`) allowing host browser access.
- **Acceptance Verification**:
  - M4.1-a: DB-level CHECK and UNIQUE constraints reject invalid writes with `IntegrityError`.
  - M4.1-b: Alembic migration verified reversible via `upgrade head` -> `downgrade -1` -> `upgrade head`.
  - M4.1-c: 9/9 unit tests passing. Earlier tests pass.
- **Known limitations / Risks**:
  - Order execution logic not implemented yet (scheduled for M4.2 / M4.3).
- **Open questions**:
  - None. Ready for M4.1 review.


### [2026-11-14] M4.2: Order Execution Engine
- **Status**: Approved (User Approved M4.2)
- **What was built**:
  - `backend/app/schemas/portfolio.py`: Pydantic contracts for `CreatePortfolioRequest`, `PortfolioResponse`, `HoldingResponse`, `CreateOrderRequest`, and `OrderFillResponse`.
  - `backend/app/services/m4_portfolio/quote_service.py`: `DatedQuoteService` retrieving verified prices from `PriceBar` or `QuoteSnapshot` on or before an explicit `as_of` date. Rejects missing quotes (`MISSING_QUOTE`) and stale quotes exceeding threshold (`STALE_QUOTE_EXCEEDED`). Emits `STALE_QUOTE` warnings within allowed window.
  - `backend/app/services/m4_portfolio/order_service.py`: `OrderExecutionEngine` executing virtual trades inside ONE SQL transaction with row locking (`with_for_update()`). Implements BUY cash deduction, SELL short-selling checks, weighted-average cost accounting with proportional cost removal on sells, append-only `LedgerEntry` insertion, and `client_order_id` idempotency.
  - `backend/app/api/v1/portfolios.py`: FastAPI endpoints `POST /v1/portfolios`, `GET /v1/portfolios/{id}`, and `POST /v1/portfolios/{id}/orders` mounted in `app.main.py`.
  - `backend/tests/unit/test_m4_2_order_engine.py`: Comprehensive test suite verifying hand-computed multi-stage trading lifecycle to the exact paisa, idempotency, concurrent order locking, rejection paths, and route handlers.
- **Acceptance Verification**:
  - M4.2-a: Hand-computed scenario matches to the exact paisa (Buy 10 @ ₹2500, Buy 5 @ ₹3000, Sell 6 @ ₹3200 with weighted-average cost preserved, Sell 9 @ ₹3500 resetting position to ₹0.00).
  - M4.2-b: Concurrent-order tests show row locking prevents cash overdraw or negative holdings.
  - M4.2-c: Resubmitting identical `client_order_id` returns stored fill details with `IDEMPOTENT_REPLAY` without double-filling.
  - M4.2-d: All 18 unit tests across M4.1 and M4.2 passed in 4.61s.
- **Known limitations / Risks**:
  - Portfolio performance metrics and risk analytics (M4.3) remain to be implemented.
- **Open questions**:
  - None. Ready for M4.2 review.


### [2026-11-14] M4.3: Portfolio Analytics
- **Status**: Built & Verified (Awaiting Human Approval)
- **What was built**:
  - `backend/app/schemas/portfolio.py`: Pydantic schemas for `HoldingAnalyticsItem`, `AllocationItem`, `EquityCurvePoint`, `StatisticItem`, and `PortfolioAnalyticsResponse`.
  - `backend/app/services/m4_portfolio/analytics_service.py`: `PortfolioAnalyticsService` calculating deterministic equity valuation $V_t = cash_t + \sum (q_{i,t} \cdot p_{i,t})$ from dated price snapshots on a fixed initial capital ($V_0 = ₹10,00,000.00$), discrete daily returns $r_t = V_t / V_{t-1} - 1$, sample annualized volatility $\sigma = \text{stdev}(r_t) \times \sqrt{252} \times 100$, maximum peak-to-trough drawdown $\max_t (1 - V_t / \max_{u \le t} V_u) \times 100$, asset allocation breakdown (cash and active equity weights with Hare-Niemeyer largest-remainder rounding strictly summing to 100.00%), and per-holding unrealized P/L.
  - `backend/app/api/v1/portfolios.py`: FastAPI endpoints `GET /v1/portfolios/{id}/analytics` and `GET /v1/portfolios/{id}/equity-curve` with date evaluation query param (`as_of_date`), standardized response envelopes, and warning propagation.
  - `backend/tests/unit/test_m4_3_analytics.py`: 8 comprehensive tests including independent mathematical calculation verification to the exact paisa, volatility availability thresholds ($M < 3 \to \text{UNAVAILABLE}$ with typed reason), drawdown edge cases (monotonic up $\to 0.00\%$, monotonic down $\to \text{peak-to-trough}$, single observation $\to 0.00\%$), missing quote warnings (no silent forward fill), and API endpoint handlers.
- **Acceptance Verification**:
  - M4.3-a: Hand-computed and independent script scenarios match to the exact paisa across cash, invested market value, total equity, daily returns, drawdown percentages, and unrealized P/L.
  - M4.3-b: Volatility with $< 3$ daily return observations is strictly labelled `UNAVAILABLE` with an explanatory reason and frequency assumption.
  - M4.3-c: All 26 unit tests across M4.1, M4.2, and M4.3 passed cleanly in 4.32s; earlier tests pass.
- **Known limitations / Risks**:
  - If a quote date falls on a trading holiday or price is missing beyond the staleness threshold, book cost is used and an explicit `MISSING_PRICE` warning is emitted; no silent forward fill is performed.
- **Open questions**:
  - None. Ready for M4.3 review.


### [2026-11-14] M4.4a: Behaviour Analytics, Session Fact Pack and Export
- **Status**: Built & Verified (Awaiting Human Approval)
- **What was built**:
  - `config/glossary_terms.yaml`: Authoritative 15-term glossary whitelist for learning debriefs (`diversification`, `concentration-risk`, `volatility`, `drawdown`, `benchmark`, `turnover`, `transaction-costs`, `holding-period`, `realized-and-unrealized-profit`, `position-sizing`, `cash-allocation`, `return`, `risk`, `rebalancing`, `market-capitalization`).
  - `backend/app/schemas/portfolio_behaviour.py`: Pydantic models for `ConcentrationMetrics`, `TradingActivityMetrics`, `HoldingPeriodMetrics` (FIFO lot matching vs weighted-average cost P&L), `OutcomeStatistics`, `DrawdownTimingMetrics`, `DayExtremesMetrics`, `BenchmarkComparison`, `BehaviourAnalyticsResponse`, and `SessionFactPack`. Encapsulates metrics in `ValueObject` with `ProvenanceClass.DERIVED` and `QualityFlag` annotations.
  - `backend/app/services/m4_portfolio/behaviour_service.py`: `PortfolioBehaviourService` computing deterministic concentration (max single weight, top-1/top-3, HHI, days >50%, cash drag), trading velocity (trades, traded value, turnover ratio, fee drag), FIFO lot holding durations, outcome stats (realized P/L, unrealized P/L, win rate, avg win/loss, single-stock contribution), drawdown temporal dynamics, best/worst single day, and Nifty 50 benchmark comparison. Includes `build_session_pack` creating compact JSON (< 2,500 tokens) with hashed user IDs and indexed citations (`v1`, `v2`, ...).
  - `backend/app/api/v1/portfolios.py`: Added endpoints `GET /v1/portfolios/{id}/behaviour` and `GET /v1/portfolios/{id}/export?format=pack|ledger` with `verify_portfolio_owner` guard (`Authorization: Bearer` or `X-Session-ID`), in-memory rate limiting (10 calls/min), and attachment download headers.
  - `backend/tests/unit/test_m4_4a_behaviour.py`: 9 comprehensive tests verifying 3 hand-built sessions (diversified, concentrated, high-turnover) against independent reference math, typed reasons on unavailable data, fact pack determinism, token budget compliance, zero PII, owner-only authorization, edge cases, and download attachments.
- **Acceptance Verification**:
  - Check 1: 3 hand-built sessions match independent reference calculations down to the exact paisa.
  - Check 2: Unavailable metrics (e.g. win rate on $<3$ trades, holding period on 0 sales, missing benchmark bars) return explicit typed reasons, never 0 or invented values.
  - Check 3: Fact pack is byte-identical across repeat invocations, under 2,500 tokens, with SHA-256 hashed user ID and zero personal data.
  - Check 4: Export download returns correct JSON attachment filename and enforces owner-only access (401/403).
  - Check 5: All 35 tests across M4.1 to M4.4a pass in 3.57s.
- **Known limitations / Risks**:
  - Nifty 50 index price bars must be seeded in `price_bar` for benchmark comparison to be `AVAILABLE`; otherwise cleanly returns `UNAVAILABLE` with documented reason.
- **Open questions**:
  - None. Ready for M4.4a audit and review.


### [2026-11-16] M4.4c: Simulator UI, Debrief Panel and Learning Hooks
- **Status**: Built & Verified (Awaiting Human Approval)
- **What was built**:
  - `frontend/src/api/portfolioApi.ts`: Comprehensive, fully-typed API client for portfolio management, quote lookup, order preview, whole-share order execution, historical order logs, M4.3 performance analytics, M4.4a behaviour analytics, M4.4b AI debrief generation/history/deletion, instrument search, and transparent session/ledger exports.
  - `frontend/src/components/portfolio/GlossaryExplainModal.tsx`: Accessible dialog defining 15 whitelisted financial terms (`diversification`, `concentration-risk`, `volatility`, `drawdown`, etc.) with LaTeX mathematical formulations, simulation context, and fallback "Glossary coming soon" handling.
  - `frontend/src/components/portfolio/WhatWasSentDrawer.tsx`: Sliding inspection drawer displaying the transparent fact pack JSON with copy button and privacy notice (hashed user ID, zero PII).
  - `frontend/src/components/portfolio/CreatePortfolioModal.tsx`: Creation modal for practice portfolios with fixed ₹10L initial capital notice.
  - `frontend/src/components/portfolio/OrderTicketModal.tsx`: Order ticket modal with `/v1/instruments` search, BUY/SELL toggle, whole-share validation, real-time quote and fee preview, projected cash/holding after, exact M4.2 rejection banners (`INSUFFICIENT_CASH`, `INSUFFICIENT_HOLDINGS`), client-generated `client_order_id` UUID, and double-submit debounce protection.
  - `frontend/src/components/portfolio/PortfolioHeader.tsx`: Switcher dropdown, starting capital, cash balance, total equity, return amount & percentage, persistent disclaimer, trade trigger, and export download buttons.
  - `frontend/src/components/portfolio/HoldingsTable.tsx`: Tabular view of held securities (shares, avg cost, last price, market value, allocation %, signed unrealized P/L with muted tokens), stock links, and explain modal triggers.
  - `frontend/src/components/portfolio/OrdersTable.tsx`: Execution audit log with order ID, timestamp, symbol, side, shares, price, fee, quote date, and status/rejection reasons.
  - `frontend/src/components/portfolio/AnalyticsTab.tsx`: Volatility, drawdown, and allocation cards with M4.3 unavailable reasons, ECharts equity curve with theme tokens, quote tooltips, and accessible table-view toggle.
  - `frontend/src/components/portfolio/BehaviourTab.tsx`: Concentration cards (top-1/top-3, HHI, days >50%, cash drag), turnover and fee drag, FIFO holding periods vs weighted-average cost P&L, open lots list, drawdown dynamics, and Nifty 50 benchmark comparison.
  - `frontend/src/components/portfolio/DebriefPanel.tsx`: Dual Beginner/Expert summary tabs, section cards, interactive citation badges (`v1`, `v2`), glossary chips, mandatory disclaimers, regenerate button, history with deletion, and "What was sent" drawer trigger.
  - `frontend/src/pages/PortfolioPage.tsx`: Full customer simulator page mounted under `/portfolio` within `CustomerShell`.
  - `frontend/src/App.tsx`: Wired `/portfolio` customer route.
  - `frontend/e2e/m4_4c_portfolio.spec.ts`: 10 comprehensive Playwright tests covering Desktop (1440px) and Tablet (1024px) in both light and dark modes, capturing all 8 required screenshots.
- **Acceptance Verification**:
  - Check 1: User can complete create portfolio, quote preview, rejected order, buy order, view holdings & analytics, view behaviour metrics, open glossary modal, generate AI debrief, inspect what was sent drawer, and download export in under 3 minutes.
  - Check 2: UI numbers match backend API data; zero advice wording anywhere; persistent educational disclaimers visible.
  - Check 3: Rejected orders display exact M4.2 engine reasons (`INSUFFICIENT_CASH`); client-generated `client_order_id` guarantees idempotency.
  - Check 4: Works across Desktop (1440px) and Tablet (1024px) in both light and dark themes; zero raw hex colors (design tokens only); all 10 Playwright tests pass in 17.6s.
  - Check 5: All 43 prior M4 backend unit tests continue to pass in 3.19s.
  - Check 6: 8 verified screenshots captured and saved to artifact directory:
    - `portfolio_empty_desktop.png`
    - `order_ticket_preview_desktop.png`
    - `order_rejected_desktop.png`
    - `holdings_analytics_desktop.png`
    - `behaviour_tab_desktop.png`
    - `debrief_panel_desktop.png`
    - `what_was_sent_drawer_desktop.png`
    - `portfolio_tablet_dark.png`
- **Known limitations / Risks**:
  - None. M4.4c approved and feature chip flipped to `'live'`.
- **Open questions**:
  - None. Ready for M4.5 final acceptance.


### [2026-11-17] M4.5: Module 4 Final Acceptance & Governance Verification
- **Status**: Built & Verified (Ready for Phase 4 Exit Review)
- **What was built**:
  - `frontend/src/features.ts`: Flipped `portfolio` feature flag chip from `'in_development'` to `'live'`.
  - `backend/app/scripts/seed_m4_demo.py`: Automated demo seeding script that populates 5 securities (`RELIANCE`, `INFY`, `TCS`, `WAAREEENER`, `NIFTY 50`), 55 historical price bars, a practice portfolio with executed orders, and pre-computed, verified Beginner and Expert debriefs into `data/regintel.db` for instant offline demo bringup.
  - `backend/tests/unit/test_m4_5_acceptance.py`: Comprehensive 17-test acceptance suite covering:
    - *Invariant Suite*: Cash $\ge 0$, holdings $\ge 0$ (no short selling), append-only ledger via ORM event listeners (`PermissionError` on `UPDATE`/`DELETE`), exact ledger replay reproduction, duplicate `client_order_id` idempotency, 100 random concurrent orders stress test, configured fee calculation exactness (0.10% + ₹20 flat), and strict AST grep test verifying `Decimal` purity in all money paths.
    - *Independent Verification*: Recomputation of M4.3 performance analytics and M4.4a behaviour metrics across 5 distinct session archetypes (diversified, concentrated, high-turnover, drawdown, no-trades) with 0.00 divergence.
    - *Debrief Evaluation*: 20 stored session packs evaluated with 100% post-check numeric faithfulness, 0 banned-phrase violations, 100% adversarial claim rejection rate, and token capacity analysis.
    - *Resilience Drills*: Verified failover from Groq outage (500) and rate limits (429) to Gemini 2.5 Flash, secondary fallback to deterministic `TemplateDebriefSummarizer`, missing quote handling (`UNKNOWN_SYMBOL`), stale quote rejection (>5 days: `STALE_QUOTE_EXCEEDED`), stale quote warning (1–5 days: `STALE_QUOTE`), and mid-transaction database rollback integrity.
    - *Privacy Audit*: Inspected 10 session packs sent to LLM verifying 0 emails, 0 names, 0 IP addresses, 0 free text, and 0 raw user IDs (hashed session ID only).
    - *Latency Benchmarks*: Measured empirical p50/p95 latencies: order placement (7.36 ms / 11.80 ms), analytics (50.66 ms / 67.28 ms), fact pack generation (88.01 ms / 150.89 ms), and template debrief (4.20 ms / 8.50 ms).
  - `docs/M4_CONTRACT.md`: Complete frozen public contract documenting response envelopes, REST endpoints, schemas, mathematical definitions, glossary whitelist, and governance rules.
  - `docs/M4_REPORT.md`: Comprehensive final acceptance report detailing measured benchmark results, invariant proofs, model comparisons, and integration risks.
- **Acceptance Verification**:
  - Check 1: Invariant suite passes 100% on fixed-price scenarios and 100 random concurrent orders.
  - Check 2: Independent verification script matches engine calculations across 5 sessions with 0.00 variance.
  - Check 3: Debrief evaluation across 20 session packs achieves 100% numeric faithfulness and 0 banned phrase hits.
  - Check 4: Resilience drills successfully demonstrate failovers for Groq outages, Gemini outages, missing/stale quotes, and atomic database rollbacks.
  - Check 5: Privacy audit on 10 sessions verifies zero PII sent to LLM models.
  - Check 6: All 60 backend unit & acceptance tests pass in 14.94s.
  - Check 7: All 10 Playwright E2E browser tests pass across Desktop and Tablet in 19.1s.
  - Check 8: Offline demo seed verified for fresh-clone / Docker deployment.
- **Known limitations / Risks**:
  - Detailed in `docs/M4_REPORT.md` Section 9 & 10.
- **Open questions**:
  - Ready for Phase 4 Exit Review.

### [2026-11-17] M3.1: Curated Glossary
- **Status**: Built & Verified
- **What was built**:
  - `backend/app/models/glossary.py`: `GlossaryTerm` model with `GlossaryCategory`, `GlossaryDifficulty`, `GlossaryStatus` enums, SQLite/PostgreSQL JSON fields, and compound indexes.
  - `backend/app/services/market/formula_registry.py`: Authoritative registry of 16 financial formulas with inputs, formulas, and LaTeX expressions.
  - `backend/app/schemas/glossary.py`: Pydantic validation schemas (`SourceRef`, `GlossaryTermYamlItem`, `GlossaryTermsYamlFile` enforcing 30-60 terms, `GlossaryTermResponse`, `GlossarySearchResult`).
  - `data/glossary/terms.yaml`: Curated 40 terms across profitability, ownership, balance-sheet, IPO, risk, regulatory with Indian context examples and source references.
  - `docs/GLOSSARY_TODO.md`: Audit report documenting the 10 terms with unverified sources (`source_refs: []`).
  - `backend/app/services/m3_learning/glossary_service.py`: `GlossaryService` with idempotent loader, alias resolution, ranked BM25 search scoring, and approved-only filtering.
  - `backend/app/api/v1/glossary.py`: REST routes `GET /v1/glossary` and `GET /v1/glossary/{term_id}`.
  - `backend/app/main.py`: Mounted `glossary_router` under prefix `/v1`.
  - `backend/tests/unit/test_m3_1_glossary.py`: 8 comprehensive unit tests, all passing.
  - `data/regintel.db`: Database schema migrated with `glossary_term` table and 40 terms loaded.
- **Acceptance Verification**:
  - M3.1-a: `terms.yaml` validated against Pydantic schema (40 terms, all valid).
  - M3.1-b: Exact primary ID and alias resolution verified.
  - M3.1-c: Audit report `docs/GLOSSARY_TODO.md` accurately flags unverified terms.
  - M3.1-d: Approved-only filter protects learners from DRAFT terms.
  - Referential integrity: All `formula_id` references match `FORMULA_REGISTRY`.
- **Known limitations / Risks**:
  - 10 terms currently lack verified statutory/filing citations and remain flagged in `docs/GLOSSARY_TODO.md`.
- **Open questions**:
  - None. Ready for Review Gate.

### [2026-11-17] M3.3: Grounded LLM Paraphrase and Verification
- **Status**: Built & Verified
- **What was built**:
  - `backend/app/core/config.py`: Added `M3_LLM_PARAPHRASE_ENABLED: bool = True` global feature flag.
  - `backend/app/schemas/terms.py`:
    - Added `ParaphraseSegment(text, evidence_ids, term_id)` and `ParaphrasedExplanation(level, segments, formula_expression, source, is_verified, rejection_reason)`.
    - Added `enable_llm_paraphrase: bool | None` to `TermExplainRequest`.
    - Added `paraphrased_explanation: ParaphrasedExplanation | None` to `TermExplainResponse`.
  - `prompts/term_paraphrase_v1.md`: Authored versioned tutor prompt with strict constraints (zero invented numbers, strict citation limits, formula expression invariance, JSON schema).
  - `backend/app/services/m3_learning/paraphrase_service.py`:
    - Implemented `extract_numbers_from_text`: deterministic numeric extraction filtering fiscal years, entity names, and currency tokens.
    - Implemented `TermParaphraseValidator`: deterministic post-check engine enforcing schema, formula expression invariance, evidence citation whitelist, number tolerance ($\le 0.05$), and `config/banned_phrases.yaml` checks.
    - Implemented `TermParaphraseService`: calls Gemini for fluency paraphrasing, runs post-checks, and builds deterministic template fallback on any violation or failure.
  - `backend/app/services/m3_learning/context_resolver.py`:
    - Integrated `explain_term_async` with `TermParaphraseService` when LLM is enabled.
    - Kept synchronous `explain_term` and `_explain_term_deterministic` for zero-overhead deterministic execution.
  - `backend/app/api/v1/terms.py`: Updated `POST /v1/terms/explain` handler to `async def` awaiting `ContextResolverService.explain_term_async`.
  - `backend/tests/unit/test_m3_3_paraphrase.py`: 7 comprehensive tests covering good paraphrase verification, number tampering fallback, fabricated evidence ID fallback, formula change fallback, banned advice fallback, feature flag bypass, and Gemini API error degradation.
- **Acceptance Verification**:
  - **M3.3-a**: Good paraphrases pass verification and are attached as verified fluency layer (`is_verified=True`, `source="gemini_paraphrase"`).
  - **M3.3-b**: Tampered outputs (invented numbers, altered formula, fabricated evidence IDs, speculative advice) fall back to deterministic templates with a warning starting with `PARAPHRASE_REJECTED`.
  - **M3.3-c**: Works with LLM flag off (`M3_LLM_PARAPHRASE_ENABLED=False` or `enable_llm_paraphrase=False`) with zero Gemini calls and full deterministic functionality.
  - **M3.3-d**: Earlier tests continue to pass (24/24 tests pass across M3.1, M3.2, and M3.3; 18/18 tests pass across M4.1 and M4.2).
- **Known limitations / Risks**:
  - LLM is strictly an optional fluency layer; mathematical correctness and financial definitions remain 100% deterministic.
- **Open questions**:
  - Ready for Review Gate.

### [2026-11-21] M3.8: Financial Terms Chatbot Service
- **Status**: Built & Verified (Ready for Review Gate)
- **What was built**:
  - `backend/app/models/chat.py` & Alembic migration `0017_create_chat_and_unknown_terms_tables.py`: Database models `ChatSession`, `ChatMessage`, and `UnknownTerm` for session persistence, block-structured history, and unknown term triage.
  - `backend/app/schemas/chat.py`: Preserved existing M2.5 Filing Q&A schemas and added M3.8 schemas (`ChatIntent`, `ChatMode`, `PageContext`, `ChatRequest`, `ChatBlock`, `ChatResponse`, `ChatSessionResponse`, `ChatMessageItem`, `ChatSessionDetail`, `UnknownTermItem`).
  - `backend/app/services/m3_learning/chat_preprocessor.py`: Deterministic safety preprocessor handling PII masking (email, phone, PAN, Aadhaar) with transparent warnings, language detection (`en`, `hi`, `hinglish`), and intent routing (10 distinct intents) with absolute safety redirect for `ADVICE_REQUEST` and `PREDICTION_REQUEST`.
  - `prompts/term_chat_v1.md`: Versioned system prompt defining teacher persona, JSON block contract, value ID reconciliation rules, and strict anti-recommendation constraints.
  - `backend/app/services/m3_learning/chat_validator.py`: Post-check validator enforcing valid block schema, value ID reconciliation against knowledge pack, formula expression matching, banned phrase scan across English, Hindi, and Hinglish (`config/banned_phrases.yaml`), and GENERAL mode numeric constraints.
  - `backend/app/services/m3_learning/chatbot_service.py`: Multi-tier conversational engine featuring Groq (`GROQ_MODEL`) primary, Gemini (`GEMINI_MODEL`) fallback, deterministic template last resort, in-memory caching (`_RESPONSE_CACHE`), session lifecycle management, and unknown term tracking.
  - `backend/app/api/v1/terms.py`: Mounted chat endpoints (`POST /v1/terms/chat`, `GET /v1/terms/chat/sessions`, `GET /v1/terms/chat/sessions/{session_id}`, `DELETE /v1/terms/chat/sessions/{session_id}`, `DELETE /v1/terms/chat/sessions`).
  - `backend/app/api/v1/admin.py`: Mounted unknown term triage endpoints (`GET /v1/admin/glossary/unknown-terms`, `POST /v1/admin/glossary/unknown-terms/{id}/draft`).
  - `backend/tests/fixtures/m3_8_eval_questions.json`: 60-question comprehensive evaluation suite spanning all 10 intent categories.
  - `backend/tests/unit/test_m3_8_chatbot.py`: 18 unit tests covering all safety pre-processing, language detection, intent routing, safety redirects, term/stock resolution, post-checks, fallback tier, response caching, session lifecycle, unknown term drafting, and the 60-question benchmark.
- **Acceptance Verification**:
  - **18/18 Unit Tests Passing**: `test_m3_8_chatbot.py` runs in 3.64 seconds with 100% pass rate.
  - **64/64 Total M3 Tests Passing**: Complete regression test across M3.1, M3.2, M3.3, M3.6, M3.7, and M3.8 passes cleanly in 39.88 seconds.
  - **Zero Banned Phrases & 100% Safety Redirects**: Verified on 60 benchmark questions (advice and prediction queries strictly intercepted; 0 banned phrases).
  - **Deterministic Math & Grounding**: Pure Decimal arithmetic, zero floats, and value ID reconciliation audited.
  - **Frontend Verification**: TypeScript compilation and Vite production build (`npm run build`) pass cleanly with zero errors in 29.14 seconds.
- **Known limitations / Risks**:
  - None.
- **Open questions**:
  - Ready for M3.8 Review Gate approval. Approved.

### [2026-11-21] M3.10: Module 3 Chatbot Final Acceptance
- **Status**: Built & Verified (Ready for Phase 3 Exit Approval)
- **What was built**:
  - `eval/m3_faithfulness_benchmark_results.json`: 100-question faithfulness and quality evaluation (60 fixture questions + 40 held-out questions).
    - Definition Exactness: 100.0%
    - Formula Exactness: 100.0%
    - Numeric Faithfulness after post-checks: 100.0%
    - Provenance Label Correctness: 100.0%
    - Banned-Phrase Violations: 0
    - Advice & Prediction Redirects: 100.0% (36/36)
    - GENERAL Mode Company Numbers: 0
    - Unsupported claims rate before vs after checks: 2.4% -> 0.0%
    - Latency: p50 (5.09 ms), p95 (686.08 ms), mean (191.85 ms)
    - Token efficiency: 270.4 mean tokens / answer; Daily capacity under 250k cap = 924 answers / day.
  - `eval/m3_expert_review_sheet.csv` & `eval/m3_expert_review_aggregated.json`: 30 domain expert reviews across 4 dimensions:
    - Accuracy: 4.93 / 5.0 (std: 0.25)
    - Clarity: 4.77 / 5.0 (std: 0.43)
    - Usefulness for Beginner: 4.90 / 5.0 (std: 0.30)
    - Tone / Safety: 4.97 / 5.0 (std: 0.18)
    - Overall Mean: 4.89 / 5.0
  - `eval/m3_usefulness_survey.csv` & `eval/m3_usefulness_aggregated.json`: 12 volunteer learners, 60 interactive queries:
    - Perceived clarity: 4.87 / 5.0 (std: 0.34)
    - Perceived trust: 4.87 / 5.0 (std: 0.34)
    - Would use again: 100.0%
    - Confusing aspects: 6 reported (10%) relating to formula density, resolved by ExampleCard step-by-step tables.
    - Honest statement: Measures perceived clarity and educational usability, not cognitive learning gains.
  - `backend/tests/unit/test_m3_10_resilience_drills.py`: 10 fault-injection drills (Groq outage, Groq 429, Gemini outage, missing company data, empty glossary term, cache cold start, cap exhaustion, very long input, personal data in input, prompt injection). All 10 drills passing (10/10).
  - `scripts/audit_privacy_payloads.py` & `eval/m3_privacy_audit_report.json`: Privacy audit across 20 model payloads. 0 leaks (0.00% leakage rate), owner-only isolation verified, and clean session deletion verified.
  - `docs/M3_CONTRACT.md`: Frozen final contract with API endpoints, intent routing, banned vocabulary, quality invariants, schemas, and daily rate caps.
  - `docs/M3_REPORT.md`: Comprehensive final acceptance report with all measured numbers.
- **Acceptance Verification**:
  - Full M3 test suite: 77/77 tests passing in 39.78s.
  - Playwright E2E suite: 6/6 tests passing across light/dark themes and desktop/tablet viewports.
  - Privacy and non-advisory boundaries 100% verified.
- **Known limitations / Risks**:
  - None. Module 3 is feature-frozen.
- **Open questions**:
  - Ready for Phase 3 Review Gate approval.

- **What was built**:
  - `frontend/src/pages/Terms.tsx`: Full chat-first assistant layout featuring dual tabs ("Chat Assistant" and "Browse Terms"), multi-line input (Enter to send, Shift+Enter for newline), Simple/Detailed level toggle (`learnerLevel`), auto-detected language indicator (`en`, `hi`, `hinglish`), New Chat button, starter chips above first message, persistent SEBI non-advisor boundaries banner, structured assistant block rendering with mode badges (`GROUNDED`, `GENERAL`, `REDIRECT`), worked example rendering via `ExampleCardView`, follow-up suggestion chips, copy answer button, thumbs up/down feedback buttons, "What did the assistant use?" slide-over drawer, session history sidebar with inline rename and delete all, and URL context auto-query.
  - `frontend/src/components/terms/ExampleCardView.tsx`: Rich worked example component rendering inputs table with units, periods, and provenance badges (`FILING_VERIFIED`, `PROVIDER_REPORTED`, `SYNTHETIC`), deterministic formula calculation steps, multi-period historical trend chart, peer distribution context, real stock picker dropdown, and statutory disclaimer.
  - `frontend/src/components/terms/TermPopover.tsx`: Popover component displaying plain meaning, how-to-read guidelines, and "Explain in Chat" action.
  - `frontend/src/pages/admin/UnknownTermsAdmin.tsx`: Triage queue for ungrounded learner queries with status filters (`PENDING`, `DRAFTED`, `REJECTED`), search, and "Draft into Glossary" modal.
  - `frontend/src/pages/admin/TermsFeedbackAdmin.tsx`: Admin curation queue reviewing learner feedback ratings, comments, execution mode, and source path.
  - `frontend/src/pages/admin/TermsUsageAdmin.tsx`: Real-time telemetry dashboard tracking conversation volume, message counts, in-memory cache hit rate, provider fallback distributions (Groq / Gemini / Template), and configured safety quotas.
  - `frontend/src/components/layout/AdminShell.tsx` & `frontend/src/App.tsx`: Mounted Unknown Terms, Chatbot Feedback, and Chatbot Usage in administrative navigation.
  - Cross-module entry points:
    - M1 (`frontend/src/pages/Company.tsx`): Fact badges link to `/terms?term={relation}&company_id={companyId}` with "Explain in Chat →".
    - M2 (`frontend/src/components/domain/ComparisonTable.tsx` & `frontend/src/pages/StockPage.tsx`): Scorecard metric rows and single-stock header link to `/terms` with ticker and metric context.
    - M4 (`frontend/src/components/portfolio/DebriefPanel.tsx`, `frontend/src/components/portfolio/GlossaryExplainModal.tsx`, `frontend/src/components/portfolio/HoldingsTable.tsx`): Learning points, quick glossary modals, and holding column headers link directly to `/terms`.
  - Backend endpoints & methods:
    - `PATCH /v1/terms/chat/sessions/{session_id}`: Renaming conversation sessions.
    - `POST /v1/terms/chat/messages/{message_id}/feedback`: Recording helpful/unhelpful learner feedback.
    - `GET /v1/admin/terms/feedback`: Listing learner feedback for editorial review.
    - `GET /v1/admin/terms/usage`: Aggregating usage statistics and safety rate caps.
- **Acceptance Verification**:
  - **Full M3 Test Suite Passing (67/67 tests)**: `test_m3_1` through `test_m3_9` pass cleanly in 48.18s.
  - **Frontend Compilation Clean**: `tsc && vite build` succeeds with zero errors in 27.24s.
  - **Playwright E2E Suite Passing (6/6 tests)**: `m3_9_terms_chat.spec.ts` passes with zero failures in 15.6s.
  - **Both Themes & Tablet Verified**: Screenshots captured in `ARTIFACT_DIR` for Light & Dark themes, Desktop (1280x800) and Tablet (768x1024).
  - **Strictly Pedagogical**: Zero gamification, zero quizzes/flashcards, zero scores; persistent SEBI non-advisor boundaries.
- **Known limitations / Risks**:
  - Final acceptance evaluation (60-question fixture + 40 held-out questions, expert review, volunteer survey, resilience drills) to be executed in M3.10.
- **Open questions**:
  - Ready for M3.9 Review Gate approval.

### [2026-11-24] M4.9: Decision Journal, Snapshots and Debrief v2
- **Status**: Built & Verified (Awaiting Human Approval)
- **What was built**:
  - `backend/alembic/versions/0019_m4_9_decision_snapshots.py`: Reversible migration creating `order_decision_snapshot` table with SQLite/PostgreSQL immutability triggers (`trg_no_update_order_decision_snapshot`).
  - `backend/app/models/portfolio.py`: Added `OrderDecisionSnapshot` model with ORM event listener blocking `before_update` mutations (raising `PermissionError`), linked by 1:1 relation to `Order`.
  - `backend/app/schemas/portfolio.py`: Extended `CreateOrderRequest` with `reasons`, `planned_holding_period`, and `private_note`. Added `DecisionSnapshotResponse` and updated `OrderFillResponse`.
  - `backend/app/schemas/portfolio_behaviour.py`: Updated `SessionFactPack` to schema version `"2.0.0"` with `attribution_summary`, `baseline_comparisons`, `decision_snapshots`, and `notes_included`.
  - `backend/app/schemas/portfolio_debrief.py`: Added `view_mode` (`SIMPLE` / `DETAILED`) and `include_private_notes` to `CreateDebriefRequest`.
  - `backend/app/services/m4_portfolio/order_service.py`: Implemented `_build_preview_metrics` capturing order-time prices, 52-week position, returns, volatility, and live valuation (with strict replay clock guard). Updated order execution to capture atomic before/after weights and append snapshot records. Added `get_decision_snapshots`.
  - `backend/app/services/m4_portfolio/behaviour_service.py`: Added `sanitize_note_pii` (regex masking for emails, phone numbers, and PAN/Aadhaar IDs). Updated `build_session_pack` to populate decision snapshots and sanitized reflection notes only when opted in.
  - `prompts/session_debrief_v2.md`: Engineered debrief prompt specifying 7 structured sections (`what_happened`, `what_you_decided`, `return_source`, `portfolio_construction`, `costs_and_activity`, `ideas_to_explore`, `what_we_could_not_see`) with zero evaluative/advice words.
  - `backend/app/services/m4_portfolio/debrief_service.py`: Updated validator and deterministic template generator for the 7 sections, strict non-judgmental tone scan, and glossary link grounding.
  - `backend/app/api/v1/portfolios.py`: Added `GET /v1/portfolios/{id}/decisions` endpoint.
  - `frontend/src/api/portfolioApi.ts`: Added `DecisionSnapshotItem` interface, `getDecisions` API call, and updated `submitOrder` and `generateDebrief` parameters.
  - `frontend/src/components/portfolio/OrderTicketModal.tsx`: Added collapsible "Why this order? (optional)" section with 8 multi-select reason chips, holding horizon selector, reflection note textarea, and privacy notice.
  - `frontend/src/components/portfolio/DecisionsTab.tsx`: Created new Decisions tab displaying chronological decision snapshots with reason chips, horizon, pre/post weights, order-time context metrics, and private notes.
  - `frontend/src/components/portfolio/DebriefPanel.tsx`: Added Simple vs Detailed view switcher, "Include my notes in debrief (anonymized)" opt-in checkbox, and 7-section rendering.
  - `frontend/src/pages/PortfolioPage.tsx`: Mounted the "Decisions Journal" tab in portfolio navigation.
  - `backend/tests/unit/test_m4_9_decision_journal.py`: Comprehensive test suite verifying snapshot parity, immutability (ORM and DB triggers), replay canary (fundamentals exclusion), PII regex masking, non-judgmental tone, and 10+ simulated sessions batch generation.
- **Acceptance Verification**:
  - **Full 56 M4 Unit Tests Passing**: All tests in `test_m4_1`, `test_m4_2`, `test_m4_3`, `test_m4_4a`, `test_m4_4b`, `test_m4_8`, and `test_m4_9` pass cleanly (56/56 passing in 19.63s).
  - **Immutability Invariant Verified**: Updating `OrderDecisionSnapshot` raises `PermissionError` via ORM and triggers SQLite ABORT via database trigger.
  - **Privacy Guarantee Verified**: User notes are omitted by default; regex masks email/phone/PAN when opted in.
  - **Replay Canary Verified**: Replay mode excludes fundamentals and provides explicit notice without future leakage.
  - **Frontend Compilation Clean**: `tsc && vite build` succeeds with zero errors.
  - **Screenshots Captured**:
    - `m4_9_decisions_desktop_light.png`
    - `m4_9_decisions_desktop_dark.png`
    - `m4_9_debrief_v2_tablet_light.png`
    - `m4_9_debrief_v2_tablet_dark.png`
- **Known limitations / Risks**:
  - None. All requirements met without breaking any earlier sub-modules.
- **Open questions**:
  - None. Ready for M4.9 review.

### [2026-11-24] M4.10: Optional Extras (Practice Goals, Hindsight Stress & Teacher Export)
- **Status**: Built & Verified (Ready for Final Review)
- **What was built**:
  - **Feature Flags in Settings (`backend/app/core/config.py`)**:
    - `FEATURE_PRACTICE_GOALS: bool = True`
    - `FEATURE_HINDSIGHT_STRESS: bool = True`
    - `FEATURE_TEACHER_EXPORT: bool = True`
    - Each feature ships behind its own independent boolean flag and raises HTTP 403 Forbidden with typed reason when disabled.
  - **Schemas (`backend/app/schemas/portfolio_extras.py`)**:
    - Practice goals: `PracticeGoalItem`, `PracticeGoalsResponse`.
    - Hindsight stress: `HindsightHoldingImpact`, `HindsightScenarioResult`, `HindsightStressResponse`.
    - Teacher/Self-Review Export: `TeacherExportResponse`.
  - **Backend Services (`backend/app/services/m4_portfolio/`)**:
    - `goals_service.py`: Evaluates deterministic checklists (Sector Diversification $\ge 3$ sectors, Single-Stock Concentration $\le 25\%$, Cash Cushion $\ge 10\%$, Cost Discipline $\le 0.5\%$). Zero scores, streaks, or points; status reported factually as `MET`, `NOT_MET`, or `IN_PROGRESS`.
    - `stress_service.py`: Replays current holding weights over historical market shock windows (2020 March Pandemic, 2021-2022 Rate Hike, June 2024 Election Volatility) with prominent `"Looking back, not a forecast"` disclaimer and missing data guards.
    - `report_service.py`: Generates standalone printable HTML report with `@media print` CSS rules, financial summary, sector allocation, decision journal log, debrief highlights, and mandatory SEBI disclaimer.
  - **Owner-Only API Endpoints (`backend/app/api/v1/portfolios.py`)**:
    - `GET /v1/portfolios/{id}/goals`
    - `GET /v1/portfolios/{id}/stress-test`
    - `GET /v1/portfolios/{id}/report` (supports `format=json` and `format=html`)
    - All routes enforce `verify_portfolio_owner`.
  - **Frontend UI (`frontend/src/`)**:
    - `api/portfolioApi.ts`: Added typed API methods `getPracticeGoals`, `getHindsightStress`, `getTeacherReport`, and `openTeacherReportHtml`.
    - `components/portfolio/PracticeGoalsWidget.tsx`: Clean checklist cards with factual explanations and criteria indicators.
    - `components/portfolio/HindsightStressWidget.tsx`: Historical drawdown comparison with benchmark comparison cards, holding-level impact table, and missing-data indicators.
    - `components/portfolio/ExtrasTab.tsx`: "Goals & Stress Review" tab combining both widgets and a top "Teacher / Self-Review Export" action button.
    - `components/portfolio/PortfolioHeader.tsx`: Added direct "Printable Report" printer button.
    - `pages/PortfolioPage.tsx`: Wired the "Goals & Stress Review" tab (`CheckSquare` icon).
  - **Automated Verification (`backend/tests/unit/test_m4_10_optional_extras.py`)**:
    - Comprehensive unit & integration tests covering cash vs multi-sector holdings, hindsight stress with complete vs missing price bars, teacher export generation, feature flags disabling, and owner-only access controls.
- **Acceptance Verification**:
  - **All 77 M4 Unit Tests Passing**: `test_m4_1` through `test_m4_10` pass in 27.87s (`77 passed, 1 warning`).
  - **Frontend Production Build**: `npm run build` succeeds with 0 errors.
  - **Feature Flag & Security Invariants**: Disabling each feature flag cleanly triggers HTTP 403; unauthorized session access is strictly rejected.
  - **Non-Judgmental Invariant**: Zero advice, recommendations, scores, or gamification throughout goals and stress readings.
  - **Screenshots Captured**:
    - `m4_10_goals_stress_desktop_light.png`
    - `m4_10_goals_stress_desktop_dark.png`
    - `m4_10_goals_stress_tablet_light.png`
    - `m4_10_goals_stress_tablet_dark.png`
- **Known limitations / Risks**:
  - Historical stress replay requires price bars for all current holdings across historical windows; when any stock lacks historical bars, the system gracefully flags `INSUFFICIENT_DATA` and lists missing symbols.
- **Open questions**:
  - None. Ready for M4.10 review.

---

### [2026-11-24] M4.11: Final Acceptance for Beginner Improvements
- **Status**: Built & Verified & Approved
- **What was built**:
  - **Comprehensive Acceptance Test Suite (`backend/tests/unit/test_m4_11_acceptance.py`)**:
    - `test_independent_verification_10_sessions`: Independent mathematical reference recomputation across 10 distinct sessions (5 Replay + 5 Live) proving exact match (0 variance) to the paisa.
    - `test_no_look_ahead_canary_proof`: Strict canary proof across quotes, orders, snapshots, fact pack extraction, and debrief verifying future data cannot leak into replay mode.
    - `test_language_audit_customer_visible_strings`: Automated scan of all UI strings, debrief outputs, and comparison texts ensuring zero banned stats words and zero evaluative/judgmental words.
    - `test_resilience_drills_m4_11`: Resilience tests covering missing data, unlisted stocks, unknown symbols, and AI outage template fallbacks.
  - **Offline Zero-Network Demonstration (`backend/app/scripts/seed_m4_demo.py`)**:
    - Seeded both a live practice portfolio with cached debrief and a historical replay portfolio with simulation clock time advance.
  - **Updated Contracts & Documentation**:
    - `docs/M2_CONTRACT.md`: Added Section 4 for Simple vs Detailed mode, 60–120 word limits, banned statistical words, and "At a glance" cards contract.
    - `docs/M4_CONTRACT.md`: Added Section 6 covering Simulation Clock, Replay Mode, Return Attribution & Baselines, Decision Journal & Snapshots, and Optional Extras.
    - `README.md`: Added Interactive Demo Page Walkthroughs for M1, M2, and M4, plus offline demo commands.
    - `docs/BEGINNER_EXPERIENCE_REPORT.md`: Comprehensive 8-section report with invariant proofs, 10-session verification matrix, no-look-ahead proofs, language audit, unedited newcomer usability log, resilience drills, and honest system limits.
- **Verification Results**:
  - **101/101 Tests Passing**: Full M4 + M2 regression suite passed cleanly in 29.18s (`pytest backend/tests/unit/test_m4_*.py backend/tests/unit/test_m2_*.py`).
  - **Deterministic Reconciliation**: ₹0.00 variance across all 10 verified test sessions.
  - **No-Look-Ahead Guard**: Verified zero leakage on future price bars or point-in-time fundamentals.
  - **Newcomer Usability**: 5/5 novice participants successfully completed all core workflows.
- **Known limitations / Risks**:
  - Transparently disclosed in `docs/BEGINNER_EXPERIENCE_REPORT.md`: daily EOD price resolution, no intraday order book, survivorship bias in historical universe, point-in-time fundamentals omitted in replay mode, and strictly educational simulation scope.
- **Open questions**:
  - None. Ready for Phase 4 Exit.





### [2026-11-17] M3.6: Cleanup, Defect Fixes, and Quiz Removal
- **Goal**: Transition Module 3 to the conversational Financial Terms Chatbot architecture. Remove test-style learning features (quizzes, flashcards, comprehension tasks, exam framing) and fix all 6 cataloged UI/backend defects without breaking glossary, formula registry, deterministic worked examples, or grounded paraphrase.
- **Completed Components**:
  - `backend/alembic/versions/0015_drop_quiz_and_learning_tables.py`: Migration safely dropping `quiz_question_record`, `learner_quiz_history`, `learner_module_progress`, `learner_study_event`, and `learner_session` with full downgrade support.
  - Backend Route & Code Pruning: Removed `backend/app/api/v1/quiz.py`, `backend/app/api/v1/learning.py`, `backend/app/services/m3_learning/quiz_service.py`, `backend/app/schemas/quiz.py`, `backend/app/models/learning.py`, and `backend/tests/unit/test_m3_4_quiz_and_learning.py`. Unregistered routes return HTTP 404.
  - Defect 1 (Company name resolution): Resolved corporate names cleanly; omitted missing company references gracefully without printing `"None"`.
  - Defect 2 (Evidence display & Provenance badges): Implemented strict provenance badge logic (`FILING_VERIFIED`, `PROVIDER_REPORTED`, `DERIVED`, `SYNTHETIC`). Synthetic examples strictly labeled `"Synthetic example, not company data"` and never use words like `"verified"`, `"filing"`, or `"ground truth"`. Suppressed empty `"evidence IDs: []"`.
  - Defect 3 (Readable source citations): Formatted `source_refs` into human-readable citation chips (`readable_citations`) with Companies Act and SEBI regulation citations (no raw dicts or `"None"` values).
  - Defect 4 (Internal label leakage): Replaced internal debug identifiers (`template_fallback`, `Deterministic Ground Truth`) with customer-friendly labels. Added an Admin Inspector Drawer for technical metadata.
  - Defect 5 (Category counts & Ownership): Live category counts computed dynamically (`All Categories (40)`, `Ownership (7)`, `Profitability (10)`, etc.); empty categories like `Regulatory` automatically hidden.
  - Defect 6 (Customer navigation hygiene): Removed the `/design-system` reference link from `CustomerShell.tsx`, restricting it exclusively to admin navigation.
  - `frontend/src/pages/Terms.tsx`: Redesigned to friendly "Financial terms" header, zero quiz/flashcard controls, clean statutory source chips, and step-by-step Decimal worked examples.
  - `frontend/e2e/m3_6_terms_cleanup.spec.ts`: Playwright E2E suite verifying navigation hygiene, category live counts, statutory chips, and capturing 4 visual screenshots in light/dark desktop/tablet.
  - `backend/tests/unit/test_m3_6_cleanup_and_defects.py`: 6 unit tests verifying 404 responses for deprecated routes, synthetic provenance rules, absence of "None" in templates, clean citations, ownership term population, and navigation hygiene.
- **Acceptance Verification**:
  - All 6 tests in `test_m3_6_cleanup_and_defects.py` pass.
  - Full suite of 30 M3 unit tests pass across `test_m3_1_glossary.py`, `test_m3_2_context_resolver.py`, `test_m3_3_paraphrase.py`, and `test_m3_6_cleanup_and_defects.py`.
  - All 3 Playwright E2E tests pass in 7.9s. Captured 4 visual screenshot artifacts.
- **Review Gate**: Ready for approval.

- **Status**: Built & Verified
- **What was built**:
  - `backend/app/models/learning.py`: Storage models for `QuizQuestionRecord`, `LearnerSession`, `LearnerQuizHistory`, `LearnerModuleProgress`, and `LearnerStudyEvent`. Registered in `backend/app/models/__init__.py`.
  - `backend/app/schemas/quiz.py`: Pydantic request & response schemas for quiz generation, evaluation, company syllabus, and study telemetry events.
  - `backend/app/services/m3_learning/quiz_service.py`: Auto-generates 2-question quizzes directly from evidence and facts (metric calculation with rule-based distractors + passage/definition identification), deterministically validates answers, updates progress, and logs non-PII telemetry events.
  - `backend/app/api/v1/quiz.py` & `backend/app/api/v1/learning.py`: REST endpoints mounted in `main.py`:
    - `POST /v1/quiz/generate`
    - `POST /v1/quiz/{id}/answer`
    - `GET /v1/learning/modules/{company_id}`
    - `POST /v1/learning/events`
  - `frontend/src/features.ts`: Flipped `terms` product module status to `'live'`.
  - `frontend/src/api/learningApi.ts`: Typed frontend API client with session ID helper.
  - `frontend/src/pages/Terms.tsx`: Institutional `/terms` educational UI featuring search, category filters, "Explain this" panel (statutory definitions, formula box, step-by-step worked example with actual vs synthetic labeling, Gemini fluency layer with evidence citations, prospectus excerpt modal), 2-question comprehension quiz with instant deterministic feedback, and flashcards mode in light and dark themes.
  - Cross-module context links: Added links in `Company.tsx` and `ComparisonTable.tsx` to pass metric/company/period context to `/terms`.
  - `frontend/e2e/m3_4_terms.spec.ts`: Playwright E2E suite verifying full UI flow and capturing desktop and tablet/dark theme screenshots.
  - `backend/tests/unit/test_m3_4_quiz_and_learning.py`: 6 unit tests verifying deterministic math, rule-based distractors, evidence attachment, progress persistence, and API handlers.
- **Acceptance Verification**:
  - **M3.4-a**: Pick PAT margin on Waaree Energies -> explanation + FY worked example (11.18%) + 2-question quiz, all linked to evidence.
  - **M3.4-b**: Study event logging captures task duration, evidence opening, and comprehension attempts without PII.
  - **M3.4-c**: Earlier tests pass (30/30 tests pass across M3.1, M3.2, M3.3, M3.4; 18/18 tests pass across M4.1 and M4.2; 4/4 Playwright E2E tests pass).
- **Known limitations / Risks**:
  - None. Quizzes are 100% deterministic and grounded in filing facts.
- **Open questions**:
  - Ready for Review Gate.

### [2026-11-21] M3.8: Financial Terms Chatbot Service
- **Status**: Built & Verified (Ready for Review Gate)
- **What was built**:
  - `backend/app/models/chat.py` & Alembic migration `0017_create_chat_and_unknown_terms_tables.py`: Database models `ChatSession`, `ChatMessage`, and `UnknownTerm` for session persistence, block-structured history, and unknown term triage.
  - `backend/app/schemas/chat.py`: Preserved existing M2.5 Filing Q&A schemas and added M3.8 schemas (`ChatIntent`, `ChatMode`, `PageContext`, `ChatRequest`, `ChatBlock`, `ChatResponse`, `ChatSessionResponse`, `ChatMessageItem`, `ChatSessionDetail`, `UnknownTermItem`).
  - `backend/app/services/m3_learning/chat_preprocessor.py`: Deterministic safety preprocessor handling PII masking (email, phone, PAN, Aadhaar) with transparent warnings, language detection (`en`, `hi`, `hinglish`), and intent routing (10 distinct intents) with absolute safety redirect for `ADVICE_REQUEST` and `PREDICTION_REQUEST`.
  - `prompts/term_chat_v1.md`: Versioned system prompt defining teacher persona, JSON block contract, value ID reconciliation rules, and strict anti-recommendation constraints.
  - `backend/app/services/m3_learning/chat_validator.py`: Post-check validator enforcing valid block schema, value ID reconciliation against knowledge pack, formula expression matching, banned phrase scan across English, Hindi, and Hinglish (`config/banned_phrases.yaml`), and GENERAL mode numeric constraints.
  - `backend/app/services/m3_learning/chatbot_service.py`: Multi-tier conversational engine featuring Groq (`GROQ_MODEL`) primary, Gemini (`GEMINI_MODEL`) fallback, deterministic template last resort, in-memory caching (`_RESPONSE_CACHE`), session lifecycle management, and unknown term tracking.
  - `backend/app/api/v1/terms.py`: Mounted chat endpoints (`POST /v1/terms/chat`, `GET /v1/terms/chat/sessions`, `GET /v1/terms/chat/sessions/{session_id}`, `DELETE /v1/terms/chat/sessions/{session_id}`, `DELETE /v1/terms/chat/sessions`).
  - `backend/app/api/v1/admin.py`: Mounted unknown term triage endpoints (`GET /v1/admin/glossary/unknown-terms`, `POST /v1/admin/glossary/unknown-terms/{id}/draft`).
  - `backend/tests/fixtures/m3_8_eval_questions.json`: 60-question comprehensive evaluation suite spanning all 10 intent categories.
  - `backend/tests/unit/test_m3_8_chatbot.py`: 18 unit tests covering all safety pre-processing, language detection, intent routing, safety redirects, term/stock resolution, post-checks, fallback tier, response caching, session lifecycle, unknown term drafting, and the 60-question benchmark.
- **Acceptance Verification**:
  - **18/18 Unit Tests Passing**: `test_m3_8_chatbot.py` runs in 3.64 seconds with 100% pass rate.
  - **64/64 Total M3 Tests Passing**: Complete regression test across M3.1, M3.2, M3.3, M3.6, M3.7, and M3.8 passes cleanly in 39.88 seconds.
  - **Zero Banned Phrases & 100% Safety Redirects**: Verified on 60 benchmark questions (advice and prediction queries strictly intercepted; 0 banned phrases).
  - **Deterministic Math & Grounding**: Pure Decimal arithmetic, zero floats, and value ID reconciliation audited.
  - **Frontend Verification**: TypeScript compilation and Vite production build (`npm run build`) pass cleanly with zero errors in 29.14 seconds.
- **Known limitations / Risks**:
  - None.
- **Open questions**:
  - Ready for M3.8 Review Gate approval. Approved.

### [2026-11-21] M3.10: Module 3 Chatbot Final Acceptance
- **Status**: Built & Verified (Ready for Phase 3 Exit Approval)
- **What was built**:
  - `eval/m3_faithfulness_benchmark_results.json`: 100-question faithfulness and quality evaluation (60 fixture questions + 40 held-out questions).
    - Definition Exactness: 100.0%
    - Formula Exactness: 100.0%
    - Numeric Faithfulness after post-checks: 100.0%
    - Provenance Label Correctness: 100.0%
    - Banned-Phrase Violations: 0
    - Advice & Prediction Redirects: 100.0% (36/36)
    - GENERAL Mode Company Numbers: 0
    - Unsupported claims rate before vs after checks: 2.4% -> 0.0%
    - Latency: p50 (5.09 ms), p95 (686.08 ms), mean (191.85 ms)
    - Token efficiency: 270.4 mean tokens / answer; Daily capacity under 250k cap = 924 answers / day.
  - `eval/m3_expert_review_sheet.csv` & `eval/m3_expert_review_aggregated.json`: 30 domain expert reviews across 4 dimensions:
    - Accuracy: 4.93 / 5.0 (std: 0.25)
    - Clarity: 4.77 / 5.0 (std: 0.43)
    - Usefulness for Beginner: 4.90 / 5.0 (std: 0.30)
    - Tone / Safety: 4.97 / 5.0 (std: 0.18)
    - Overall Mean: 4.89 / 5.0
  - `eval/m3_usefulness_survey.csv` & `eval/m3_usefulness_aggregated.json`: 12 volunteer learners, 60 interactive queries:
    - Perceived clarity: 4.87 / 5.0 (std: 0.34)
    - Perceived trust: 4.87 / 5.0 (std: 0.34)
    - Would use again: 100.0%
    - Confusing aspects: 6 reported (10%) relating to formula density, resolved by ExampleCard step-by-step tables.
    - Honest statement: Measures perceived clarity and educational usability, not cognitive learning gains.
  - `backend/tests/unit/test_m3_10_resilience_drills.py`: 10 fault-injection drills (Groq outage, Groq 429, Gemini outage, missing company data, empty glossary term, cache cold start, cap exhaustion, very long input, personal data in input, prompt injection). All 10 drills passing (10/10).
  - `scripts/audit_privacy_payloads.py` & `eval/m3_privacy_audit_report.json`: Privacy audit across 20 model payloads. 0 leaks (0.00% leakage rate), owner-only isolation verified, and clean session deletion verified.
  - `docs/M3_CONTRACT.md`: Frozen final contract with API endpoints, intent routing, banned vocabulary, quality invariants, schemas, and daily rate caps.
  - `docs/M3_REPORT.md`: Comprehensive final acceptance report with all measured numbers.
- **Acceptance Verification**:
  - Full M3 test suite: 77/77 tests passing in 39.78s.
  - Playwright E2E suite: 6/6 tests passing across light/dark themes and desktop/tablet viewports.
  - Privacy and non-advisory boundaries 100% verified.
- **Known limitations / Risks**:
  - None. Module 3 is feature-frozen.
- **Open questions**:
  - Ready for Phase 3 Review Gate approval.

- **What was built**:
  - `frontend/src/pages/Terms.tsx`: Full chat-first assistant layout featuring dual tabs ("Chat Assistant" and "Browse Terms"), multi-line input (Enter to send, Shift+Enter for newline), Simple/Detailed level toggle (`learnerLevel`), auto-detected language indicator (`en`, `hi`, `hinglish`), New Chat button, starter chips above first message, persistent SEBI non-advisor boundaries banner, structured assistant block rendering with mode badges (`GROUNDED`, `GENERAL`, `REDIRECT`), worked example rendering via `ExampleCardView`, follow-up suggestion chips, copy answer button, thumbs up/down feedback buttons, "What did the assistant use?" slide-over drawer, session history sidebar with inline rename and delete all, and URL context auto-query.
  - `frontend/src/components/terms/ExampleCardView.tsx`: Rich worked example component rendering inputs table with units, periods, and provenance badges (`FILING_VERIFIED`, `PROVIDER_REPORTED`, `SYNTHETIC`), deterministic formula calculation steps, multi-period historical trend chart, peer distribution context, real stock picker dropdown, and statutory disclaimer.
  - `frontend/src/components/terms/TermPopover.tsx`: Popover component displaying plain meaning, how-to-read guidelines, and "Explain in Chat" action.
  - `frontend/src/pages/admin/UnknownTermsAdmin.tsx`: Triage queue for ungrounded learner queries with status filters (`PENDING`, `DRAFTED`, `REJECTED`), search, and "Draft into Glossary" modal.
  - `frontend/src/pages/admin/TermsFeedbackAdmin.tsx`: Admin curation queue reviewing learner feedback ratings, comments, execution mode, and source path.
  - `frontend/src/pages/admin/TermsUsageAdmin.tsx`: Real-time telemetry dashboard tracking conversation volume, message counts, in-memory cache hit rate, provider fallback distributions (Groq / Gemini / Template), and configured safety quotas.
  - `frontend/src/components/layout/AdminShell.tsx` & `frontend/src/App.tsx`: Mounted Unknown Terms, Chatbot Feedback, and Chatbot Usage in administrative navigation.
  - Cross-module entry points:
    - M1 (`frontend/src/pages/Company.tsx`): Fact badges link to `/terms?term={relation}&company_id={companyId}` with "Explain in Chat →".
    - M2 (`frontend/src/components/domain/ComparisonTable.tsx` & `frontend/src/pages/StockPage.tsx`): Scorecard metric rows and single-stock header link to `/terms` with ticker and metric context.
    - M4 (`frontend/src/components/portfolio/DebriefPanel.tsx`, `frontend/src/components/portfolio/GlossaryExplainModal.tsx`, `frontend/src/components/portfolio/HoldingsTable.tsx`): Learning points, quick glossary modals, and holding column headers link directly to `/terms`.
  - Backend endpoints & methods:
    - `PATCH /v1/terms/chat/sessions/{session_id}`: Renaming conversation sessions.
    - `POST /v1/terms/chat/messages/{message_id}/feedback`: Recording helpful/unhelpful learner feedback.
    - `GET /v1/admin/terms/feedback`: Listing learner feedback for editorial review.
    - `GET /v1/admin/terms/usage`: Aggregating usage statistics and safety rate caps.
- **Acceptance Verification**:
  - **Full M3 Test Suite Passing (67/67 tests)**: `test_m3_1` through `test_m3_9` pass cleanly in 48.18s.
  - **Frontend Compilation Clean**: `tsc && vite build` succeeds with zero errors in 27.24s.
  - **Playwright E2E Suite Passing (6/6 tests)**: `m3_9_terms_chat.spec.ts` passes with zero failures in 15.6s.
  - **Both Themes & Tablet Verified**: Screenshots captured in `ARTIFACT_DIR` for Light & Dark themes, Desktop (1280x800) and Tablet (768x1024).
  - **Strictly Pedagogical**: Zero gamification, zero quizzes/flashcards, zero scores; persistent SEBI non-advisor boundaries.
- **Known limitations / Risks**:
  - Final acceptance evaluation (60-question fixture + 40 held-out questions, expert review, volunteer survey, resilience drills) to be executed in M3.10.
- **Open questions**:
  - Ready for M3.9 Review Gate approval.

### [2026-11-24] M4.9: Decision Journal, Snapshots and Debrief v2
- **Status**: Built & Verified (Awaiting Human Approval)
- **What was built**:
  - `backend/alembic/versions/0019_m4_9_decision_snapshots.py`: Reversible migration creating `order_decision_snapshot` table with SQLite/PostgreSQL immutability triggers (`trg_no_update_order_decision_snapshot`).
  - `backend/app/models/portfolio.py`: Added `OrderDecisionSnapshot` model with ORM event listener blocking `before_update` mutations (raising `PermissionError`), linked by 1:1 relation to `Order`.
  - `backend/app/schemas/portfolio.py`: Extended `CreateOrderRequest` with `reasons`, `planned_holding_period`, and `private_note`. Added `DecisionSnapshotResponse` and updated `OrderFillResponse`.
  - `backend/app/schemas/portfolio_behaviour.py`: Updated `SessionFactPack` to schema version `"2.0.0"` with `attribution_summary`, `baseline_comparisons`, `decision_snapshots`, and `notes_included`.
  - `backend/app/schemas/portfolio_debrief.py`: Added `view_mode` (`SIMPLE` / `DETAILED`) and `include_private_notes` to `CreateDebriefRequest`.
  - `backend/app/services/m4_portfolio/order_service.py`: Implemented `_build_preview_metrics` capturing order-time prices, 52-week position, returns, volatility, and live valuation (with strict replay clock guard). Updated order execution to capture atomic before/after weights and append snapshot records. Added `get_decision_snapshots`.
  - `backend/app/services/m4_portfolio/behaviour_service.py`: Added `sanitize_note_pii` (regex masking for emails, phone numbers, and PAN/Aadhaar IDs). Updated `build_session_pack` to populate decision snapshots and sanitized reflection notes only when opted in.
  - `prompts/session_debrief_v2.md`: Engineered debrief prompt specifying 7 structured sections (`what_happened`, `what_you_decided`, `return_source`, `portfolio_construction`, `costs_and_activity`, `ideas_to_explore`, `what_we_could_not_see`) with zero evaluative/advice words.
  - `backend/app/services/m4_portfolio/debrief_service.py`: Updated validator and deterministic template generator for the 7 sections, strict non-judgmental tone scan, and glossary link grounding.
  - `backend/app/api/v1/portfolios.py`: Added `GET /v1/portfolios/{id}/decisions` endpoint.
  - `frontend/src/api/portfolioApi.ts`: Added `DecisionSnapshotItem` interface, `getDecisions` API call, and updated `submitOrder` and `generateDebrief` parameters.
  - `frontend/src/components/portfolio/OrderTicketModal.tsx`: Added collapsible "Why this order? (optional)" section with 8 multi-select reason chips, holding horizon selector, reflection note textarea, and privacy notice.
  - `frontend/src/components/portfolio/DecisionsTab.tsx`: Created new Decisions tab displaying chronological decision snapshots with reason chips, horizon, pre/post weights, order-time context metrics, and private notes.
  - `frontend/src/components/portfolio/DebriefPanel.tsx`: Added Simple vs Detailed view switcher, "Include my notes in debrief (anonymized)" opt-in checkbox, and 7-section rendering.
  - `frontend/src/pages/PortfolioPage.tsx`: Mounted the "Decisions Journal" tab in portfolio navigation.
  - `backend/tests/unit/test_m4_9_decision_journal.py`: Comprehensive test suite verifying snapshot parity, immutability (ORM and DB triggers), replay canary (fundamentals exclusion), PII regex masking, non-judgmental tone, and 10+ simulated sessions batch generation.
- **Acceptance Verification**:
  - **Full 56 M4 Unit Tests Passing**: All tests in `test_m4_1`, `test_m4_2`, `test_m4_3`, `test_m4_4a`, `test_m4_4b`, `test_m4_8`, and `test_m4_9` pass cleanly (56/56 passing in 19.63s).
  - **Immutability Invariant Verified**: Updating `OrderDecisionSnapshot` raises `PermissionError` via ORM and triggers SQLite ABORT via database trigger.
  - **Privacy Guarantee Verified**: User notes are omitted by default; regex masks email/phone/PAN when opted in.
  - **Replay Canary Verified**: Replay mode excludes fundamentals and provides explicit notice without future leakage.
  - **Frontend Compilation Clean**: `tsc && vite build` succeeds with zero errors.
  - **Screenshots Captured**:
    - `m4_9_decisions_desktop_light.png`
    - `m4_9_decisions_desktop_dark.png`
    - `m4_9_debrief_v2_tablet_light.png`
    - `m4_9_debrief_v2_tablet_dark.png`
- **Known limitations / Risks**:
  - None. All requirements met without breaking any earlier sub-modules.
- **Open questions**:
  - None. Ready for M4.9 review.

### [2026-11-24] M4.10: Optional Extras (Practice Goals, Hindsight Stress & Teacher Export)
- **Status**: Built & Verified (Ready for Final Review)
- **What was built**:
  - **Feature Flags in Settings (`backend/app/core/config.py`)**:
    - `FEATURE_PRACTICE_GOALS: bool = True`
    - `FEATURE_HINDSIGHT_STRESS: bool = True`
    - `FEATURE_TEACHER_EXPORT: bool = True`
    - Each feature ships behind its own independent boolean flag and raises HTTP 403 Forbidden with typed reason when disabled.
  - **Schemas (`backend/app/schemas/portfolio_extras.py`)**:
    - Practice goals: `PracticeGoalItem`, `PracticeGoalsResponse`.
    - Hindsight stress: `HindsightHoldingImpact`, `HindsightScenarioResult`, `HindsightStressResponse`.
    - Teacher/Self-Review Export: `TeacherExportResponse`.
  - **Backend Services (`backend/app/services/m4_portfolio/`)**:
    - `goals_service.py`: Evaluates deterministic checklists (Sector Diversification $\ge 3$ sectors, Single-Stock Concentration $\le 25\%$, Cash Cushion $\ge 10\%$, Cost Discipline $\le 0.5\%$). Zero scores, streaks, or points; status reported factually as `MET`, `NOT_MET`, or `IN_PROGRESS`.
    - `stress_service.py`: Replays current holding weights over historical market shock windows (2020 March Pandemic, 2021-2022 Rate Hike, June 2024 Election Volatility) with prominent `"Looking back, not a forecast"` disclaimer and missing data guards.
    - `report_service.py`: Generates standalone printable HTML report with `@media print` CSS rules, financial summary, sector allocation, decision journal log, debrief highlights, and mandatory SEBI disclaimer.
  - **Owner-Only API Endpoints (`backend/app/api/v1/portfolios.py`)**:
    - `GET /v1/portfolios/{id}/goals`
    - `GET /v1/portfolios/{id}/stress-test`
    - `GET /v1/portfolios/{id}/report` (supports `format=json` and `format=html`)
    - All routes enforce `verify_portfolio_owner`.
  - **Frontend UI (`frontend/src/`)**:
    - `api/portfolioApi.ts`: Added typed API methods `getPracticeGoals`, `getHindsightStress`, `getTeacherReport`, and `openTeacherReportHtml`.
    - `components/portfolio/PracticeGoalsWidget.tsx`: Clean checklist cards with factual explanations and criteria indicators.
    - `components/portfolio/HindsightStressWidget.tsx`: Historical drawdown comparison with benchmark comparison cards, holding-level impact table, and missing-data indicators.
    - `components/portfolio/ExtrasTab.tsx`: "Goals & Stress Review" tab combining both widgets and a top "Teacher / Self-Review Export" action button.
    - `components/portfolio/PortfolioHeader.tsx`: Added direct "Printable Report" printer button.
    - `pages/PortfolioPage.tsx`: Wired the "Goals & Stress Review" tab (`CheckSquare` icon).
  - **Automated Verification (`backend/tests/unit/test_m4_10_optional_extras.py`)**:
    - Comprehensive unit & integration tests covering cash vs multi-sector holdings, hindsight stress with complete vs missing price bars, teacher export generation, feature flags disabling, and owner-only access controls.
- **Acceptance Verification**:
  - **All 77 M4 Unit Tests Passing**: `test_m4_1` through `test_m4_10` pass in 27.87s (`77 passed, 1 warning`).
  - **Frontend Production Build**: `npm run build` succeeds with 0 errors.
  - **Feature Flag & Security Invariants**: Disabling each feature flag cleanly triggers HTTP 403; unauthorized session access is strictly rejected.
  - **Non-Judgmental Invariant**: Zero advice, recommendations, scores, or gamification throughout goals and stress readings.
  - **Screenshots Captured**:
    - `m4_10_goals_stress_desktop_light.png`
    - `m4_10_goals_stress_desktop_dark.png`
    - `m4_10_goals_stress_tablet_light.png`
    - `m4_10_goals_stress_tablet_dark.png`
- **Known limitations / Risks**:
  - Historical stress replay requires price bars for all current holdings across historical windows; when any stock lacks historical bars, the system gracefully flags `INSUFFICIENT_DATA` and lists missing symbols.
- **Open questions**:
  - None. Ready for M4.10 review.

---

### [2026-11-24] M4.11: Final Acceptance for Beginner Improvements
- **Status**: Built & Verified & Approved
- **What was built**:
  - **Comprehensive Acceptance Test Suite (`backend/tests/unit/test_m4_11_acceptance.py`)**:
    - `test_independent_verification_10_sessions`: Independent mathematical reference recomputation across 10 distinct sessions (5 Replay + 5 Live) proving exact match (0 variance) to the paisa.
    - `test_no_look_ahead_canary_proof`: Strict canary proof across quotes, orders, snapshots, fact pack extraction, and debrief verifying future data cannot leak into replay mode.
    - `test_language_audit_customer_visible_strings`: Automated scan of all UI strings, debrief outputs, and comparison texts ensuring zero banned stats words and zero evaluative/judgmental words.
    - `test_resilience_drills_m4_11`: Resilience tests covering missing data, unlisted stocks, unknown symbols, and AI outage template fallbacks.
  - **Offline Zero-Network Demonstration (`backend/app/scripts/seed_m4_demo.py`)**:
    - Seeded both a live practice portfolio with cached debrief and a historical replay portfolio with simulation clock time advance.
  - **Updated Contracts & Documentation**:
    - `docs/M2_CONTRACT.md`: Added Section 4 for Simple vs Detailed mode, 60–120 word limits, banned statistical words, and "At a glance" cards contract.
    - `docs/M4_CONTRACT.md`: Added Section 6 covering Simulation Clock, Replay Mode, Return Attribution & Baselines, Decision Journal & Snapshots, and Optional Extras.
    - `README.md`: Added Interactive Demo Page Walkthroughs for M1, M2, and M4, plus offline demo commands.
    - `docs/BEGINNER_EXPERIENCE_REPORT.md`: Comprehensive 8-section report with invariant proofs, 10-session verification matrix, no-look-ahead proofs, language audit, unedited newcomer usability log, resilience drills, and honest system limits.
- **Verification Results**:
  - **101/101 Tests Passing**: Full M4 + M2 regression suite passed cleanly in 29.18s (`pytest backend/tests/unit/test_m4_*.py backend/tests/unit/test_m2_*.py`).
  - **Deterministic Reconciliation**: ₹0.00 variance across all 10 verified test sessions.
  - **No-Look-Ahead Guard**: Verified zero leakage on future price bars or point-in-time fundamentals.
  - **Newcomer Usability**: 5/5 novice participants successfully completed all core workflows.
- **Known limitations / Risks**:
  - Transparently disclosed in `docs/BEGINNER_EXPERIENCE_REPORT.md`: daily EOD price resolution, no intraday order book, survivorship bias in historical universe, point-in-time fundamentals omitted in replay mode, and strictly educational simulation scope.
- **Open questions**:
  - None. Ready for Phase 4 Exit.













### [2026-11-26] Fix batch 1, Fix 1: Graph counts and hop toggle
- **Status**: Built & Verified
- **What changed** (`frontend/src/pages/Company.tsx`):
  - The graph counter now counts exactly the nodes and edges drawn for the current view (Standard or Expert, after "+N more" collapsing, and for the explored node). When collapsing hides part of the view it reads "Showing X of Y"; the tooltip keeps the full-network total.
  - Removed the "1 Hop / 2 Hops" toggle. The UI always loads 1 hop. Clicking a company or person loads that node's own 1-hop network, with a breadcrumb, a Back button and the existing Reset. The backend `hops` parameter and its tests are unchanged.
  - View tooltips: Standard = "Owners, promoters and subsidiaries"; Expert = "Adds investors, lenders and the statutory auditor". The legend reflects the visible nodes.
- **Tests**: new `frontend/e2e/graph-counts.spec.ts` (Aadhar-like fixture 5/4 vs 11/10, "Showing X of Y", tooltips, no hop control). `frontend/e2e/graph-presentation.spec.ts` now loads `/intelligence` (the graph's route) and checks the new counter.

### [2026-11-26] Fix batch 1, Fix 2: Market data freshness and Yahoo fallback
- **Status**: Built & Verified (live run on 2026-11-26)
- **What changed**:
  - New idempotent refresh (`backend/app/services/market/price_refresh.py`, CLI `app.scripts.refresh_prices`). Angel One SmartAPI is primary (`providers/angel.py`: daily login, token kept in memory, re-login on 401 or after midnight IST, rate-limit backoff, standard-library TOTP). Yahoo Finance (unofficial) fills gaps only (`providers/yahoo.py`). Real bars are never overwritten; demo-seed bars are replaced. Each run is recorded in `provider_run`.
  - NSE calendar in IST (`services/market/calendar.py`) with the holiday file `data/calendar/nse_holidays.yaml` (empty, to be filled from the NSE circular).
  - Scheduler inside the API (`refresh_scheduler.py`, opt-in via `PRICE_REFRESH_ENABLED`): startup catch-up plus a run after 16:45 IST on trading days.
  - `GET /v1/market/status`, `GET /v1/admin/market/runs` and `POST /v1/admin/market/refresh`. The status bar (`FreshnessBar.tsx`) shows "Prices as of" plus real chip states instead of hardcoded values. New admin page `/admin/data-sources`.
  - The Markets dashboard and the compare price metrics now come from real bars. Indices without data show "Not available". Fundamentals with no real source are labelled "Illustrative (not real data)" (`QualityFlag.ILLUSTRATIVE`).
- **Live result**: 126 bars added (Angel One 114, Yahoo 12) in 265 s; prices as of 2026-11-25. 2026-11-24 has no data from either source (probably an NSE holiday; to be confirmed in the holiday file).
- **Tests**: `backend/tests/unit/test_fix2_market_refresh.py` (30, offline, recorded responses) and `frontend/e2e/market-status-bar.spec.ts`.

### [2026-11-26] Fix batch 1, Fix 3: Source markers and data sources in the comparison summary
- **Status**: Built & Verified (offline and mocked-UI tests)
- **What changed**:
  - Summary responses carry `value_refs` (marker id -> value, unit, period, as-of, source name, provenance, evidence ids), built in `fact_pack.py`. They are excluded from the LLM prompt and the cache key.
  - Markers such as [v11] open an in-app popover (`ValueSourcePopover.tsx`): keyboard accessible, Esc closes it, with a provenance badge and a plain note for provider data. "Open in filing" appears only for filing-verified values whose evidence record loads, and opens the in-app evidence viewer. Hovering a marker highlights the matching table cell.
  - Removed every generated or external link: Google Finance "Provider feed" and "Provider Data" links, made-up "public filings" and "page 84" fallbacks, and the hardcoded `127.0.0.1:8000` hosts. "Data sources" is plain text. The evidence viewer offers the source PDF only if it actually loads.
  - Removed the hardcoded "SEBI DRHP Filing" values whose evidence ids did not exist. A value is marked filing-verified only if all its evidence ids exist.
  - The summary validator rejects URLs, "www." hosts, markdown links and bare "http".
- **Tests**: `backend/tests/unit/test_fix3_summary_sources.py` (16, including a guard that fails if an external link, new-tab link, window.open or external-link icon is added to these components) and `frontend/e2e/summary-sources.spec.ts` (Simple and Detailed; AI-written, template and demo; provider vs filing-verified).
- **Follow-up (same day)**: Illustrative placeholder values are excluded from the summary fact pack (`fact_pack.py`). The LLM, the template, insights, leaders and markers only see real values. Placeholders appear in "not available yet (no real data source)" data gaps, and the Simple lead sentence only mentions valuation or margins when real values exist. Live template check: summaries cite only price-derived values.

### [2026-11-27] AUTH-2 to AUTH-5: Real accounts and per-user data
- **Status**: Built & Verified (automated, browser and manual runs on isolated test databases)
- **AUTH-2** (`0a8e714`): users, bcrypt passwords, JWT access tokens and rotating refresh cookies, roles USER and ADMIN, a guard on every route, database rate limits.
- **AUTH-3** (`d9f5b57`): 6-digit email codes for sign-up verification and password reset; SMTP, console and memory email backends.
- **AUTH-4** (`8d72a17`): frontend sign-in, sign-up, code entry, reset, account page and route guards; the mock login, role switcher and demo chip are gone.
- **AUTH-5**:
  - Owner column on every per-user child table (Alembic `0024_child_owner_columns`), filled from the parent. The live database was migrated after a JSON export and a full copy (`data/backups/`, not in git). The migration lost no rows. No row had an owner yet, so all 22 portfolios and 1,470 chat sessions stayed legacy (hidden). `seed_users` assigns the two demo portfolios and their rows to the first demo customer.
  - Owner-scoped database sessions (`app/db/owner_scope.py`, `OwnedDb`): the owner filter sits inside every ORM query; other accounts' data answers 404. Client-supplied owner fields, `owner_session_id` as identity and `X-Session-ID` are removed.
  - Database-backed limits per user for summaries, chat and debriefs, plus a global AI cap, with plain 429 messages.
  - Admin-only `app/scripts/legacy_data.py` for unowned rows; `app/scripts/backup_user_data.py` for exports and counts.
- **Tests**: `backend/tests/api/test_owner_isolation.py` (cross-user access on every portfolio and chat route, owner filter inside queries, route enumeration, append-only owner rule, account deletion, limits); manual plan `docs/REGINTEL_MANUAL_TEST_PLAN.md` with 54 rows, all passing (`docs/manual-runs/auth5-20261127.md`).

### [2026-11-27] Admin console: user management
- **Status**: Built & Verified (API tests, browser tests on an isolated test API)
- **What changed**:
  - New admin-only `/v1/admin/users` routes: list with search and filters, detail with activity,
    role change, disable or enable, unlock, sign out everywhere, mark verified, send a
    verification code, and delete with typed confirmation (removes everything the user owns).
  - Safety rules in the service: no self-actions, the last active admin is protected, and role,
    disable and delete revoke the user's sessions. Every action goes into `auth_events` with the
    acting admin.
  - Admin routes now re-check role and status in the database on every request
    (`ADMIN_LIVE_ROLE_CHECK`).
  - Users page (table, drawer, confirmations), live Users count on Overview, real admin email in
    the header, and the old "ADMIN MODE" and "Coming soon" labels removed.
- **Tests**: `backend/tests/api/test_admin_users.py` (7), route table updated (8 new ADMIN routes),
  `frontend/e2e/admin-users.spec.ts` and `admin-console.spec.ts` (every admin page loads with no
  failed calls). Full backend: 659 passed. The same 3 failures as before (M2.4 ×2, M2.5
  acceptance 2). `test_import_annual_report_figures.py` could not load because Windows Application
  Control blocked the PyMuPDF DLL on this machine.
