# RegIntel Finance: Module 1 Public Contract Specification (Frozen)

- **Corpus Version**: `m1-v1`
- **Schema Version**: `1.0`
- **Status**: FROZEN for Module 2 (Comparison & Dashboard), Module 3 (Financial Terms), and Module 4 (Virtual Portfolio).

---

## 1. Overview and Purpose

This document defines the frozen public and administrative API contract for **Module 1 (ECREx Pipeline - Evidence-Constrained Regulatory Extraction)**. 

All consumers in M2, M3, and M4 interact with the Module 1 corpus exclusively through:
1. **HTTP REST API** conforming to the Part A6 shared response envelope.
2. **Canonical SQL Database** storing verified facts, evidence passages, entity registries, and review audit trails.
3. **Neo4j Knowledge Graph** projected idempotently via transactional outbox events.
4. **Strongly-typed TypeScript Client** (`frontend/src/api/client.ts`).

---

## 2. Shared Response Envelope (Part A6)

Every JSON response returned by the RegIntel Finance API is wrapped in a uniform envelope:

```json
{
  "schema_version": "1.0",
  "request_id": "req_01h7x...",
  "corpus_version": "m1-v1",
  "as_of": "2026-11-01T06:00:00Z",
  "status": "ok",
  "warnings": [
    {
      "code": "WARN_CODE",
      "message": "Human-readable explanation"
    }
  ],
  "evidence_ids": ["ev_waaree_rev_01"],
  "data": { ... }
}
```

### Envelope Fields:
- `schema_version`: String literal `"1.0"`.
- `request_id`: UUID or alphanumeric ID assigned by `RequestIdMiddleware` (or echoed from incoming `X-Request-ID` header).
- `corpus_version`: String literal `"m1-v1"`.
- `as_of`: ISO-8601 UTC timestamp of execution.
- `status`: `"ok"` on success, `"error"` on failure.
- `warnings`: Array of structured warnings (e.g. stale projection, currency mismatch).
- `evidence_ids`: Array of evidence UUIDs supporting the payload data.
- `data`: Type-specific response payload (null when status is `"error"`).

---

## 3. Public Consumer Endpoints (M2–M4 Contract)

These endpoints provide read access to companies, accepted facts, graph topology, evidence quotes, and source PDF streams.

### 3.1 Search Companies
- **Method & Path**: `GET /v1/companies`
- **Query Parameters**:
  - `query` (string, optional): Search filter matching canonical name, CIN, ISIN, or approved aliases.
- **Response Data Payload**:
```json
{
  "total_count": 2,
  "companies": [
    {
      "company_id": "comp_waaree_01",
      "canonical_name": "Waaree Energies Limited",
      "cin": "U29299MH1990PLC059468",
      "isin": "INE739V01019",
      "sector": "Renewable Energy (Solar PV Modules)",
      "aliases": ["Waaree", "Waaree Energies"],
      "covered_filings": [
        {
          "document_id": "doc_waaree_drhp",
          "version_id": "ver_waaree_drhp_v1",
          "filing_type": "DRHP",
          "title": "Waaree Energies Limited Draft Red Herring Prospectus",
          "version_label": "DRHP-2024",
          "status": "PARSED",
          "storage_ref": "filings/doc_waaree_drhp/v1.pdf"
        }
      ]
    }
  ]
}
```

### 3.2 List Company Facts
- **Method & Path**: `GET /v1/companies/{company_id}/facts`
- **Query Parameters**:
  - `relation_type` (string, optional): Filter by closed relation (e.g. `REVENUE_FROM_OPERATIONS`, `SUBSIDIARY_OF`).
  - `metric` (string, optional): Filter by metric ID.
  - `period` (string, optional): Fiscal period (e.g. `FY2024`, `FY2023`).
  - `basis` (string, optional): `"consolidated"` or `"standalone"`.
  - `include_all` (boolean, default: `false`): If true, returns `NEEDS_REVIEW` and `CONFLICT` facts in addition to `ACCEPTED` facts.
  - `page` (integer, default: 1): 1-based page index.
  - `size` (integer, default: 50, max: 100): Page size.
- **Response Data Payload**:
```json
{
  "company_id": "comp_waaree_01",
  "canonical_name": "Waaree Energies Limited",
  "total_count": 1,
  "page": 1,
  "size": 50,
  "facts": [
    {
      "fact_id": "fact_waaree_rev_01",
      "subject": "Waaree Energies Limited",
      "subject_entity_id": "ent_waaree_01",
      "subject_mention": "Waaree Energies Limited",
      "relation": "REVENUE_FROM_OPERATIONS",
      "object": null,
      "object_entity_id": null,
      "object_mention": null,
      "value_numeric": 11398.33,
      "unit": "INR Crore",
      "period": "FY2024",
      "basis": "consolidated",
      "status": "ACCEPTED",
      "evidence_ids": ["ev_waaree_rev_01"],
      "source_summary": {
        "document_id": "doc_waaree_drhp",
        "document_title": "Draft Red Herring Prospectus",
        "filing_type": "DRHP",
        "version_id": "ver_waaree_drhp_v1",
        "version_label": "DRHP-2024",
        "page": 84
      },
      "conflict": false,
      "superseded_by": null,
      "created_at": "2026-10-28T12:00:00Z"
    }
  ]
}
```

### 3.3 Company Knowledge Graph
- **Method & Path**: `GET /v1/companies/{company_id}/graph`
- **Query Parameters**:
  - `hops` (integer, default: 1, allowed: `1` or `2`): Graph neighborhood depth. The UI always requests 1 hop (no depth toggle since fix batch 1); users explore further by clicking a node, which loads that node's own 1-hop network. `hops=2` remains available to API clients.
  - `relations` (comma-separated string, optional): Closed relation whitelist.
  - `period` (string, optional): Filter edges by fiscal period.
  - `limit` (integer, default: 50, max: 150): Maximum nodes/edges returned.
- **Response Data Payload** (Cytoscape.js compatible):
```json
{
  "nodes": [
    {
      "data": {
        "id": "ent_waaree_01",
        "label": "Waaree Energies Limited",
        "entity_type": "COMPANY",
        "cin": "U29299MH1990PLC059468",
        "isin": "INE739V01019"
      }
    },
    {
      "data": {
        "id": "ent_hitesh_02",
        "label": "Hitesh Chimanlal Doshi",
        "entity_type": "PERSON",
        "cin": null,
        "isin": null
      }
    }
  ],
  "edges": [
    {
      "data": {
        "id": "fact_promoter_01",
        "source": "ent_hitesh_02",
        "target": "ent_waaree_01",
        "label": "PROMOTER_OF",
        "relation_type": "PROMOTER_OF",
        "value": null,
        "unit": null,
        "period": "FY2024",
        "basis": "consolidated",
        "evidence_ids": ["ev_promoter_01"],
        "document_version_id": "ver_waaree_drhp_v1"
      }
    }
  ],
  "truncated": false,
  "node_count": 2,
  "edge_count": 1,
  "is_stale": false
}
```

### 3.4 Evidence Detail
- **Method & Path**: `GET /v1/evidence/{evidence_id}`
- **Response Data Payload**:
```json
{
  "evidence_id": "ev_waaree_rev_01",
  "doc_id": "doc_waaree_drhp",
  "version_id": "ver_waaree_drhp_v1",
  "document_title": "Waaree Energies Limited Draft Red Herring Prospectus",
  "version_label": "DRHP-2024",
  "page": 84,
  "bbox": {
    "x0": 50.0,
    "y0": 100.0,
    "x1": 550.0,
    "y1": 130.0
  },
  "quote": "Waaree Energies Limited reported revenue from operations increased by 68.8% to ₹ 11,398.33 crore in Fiscal 2024...",
  "section_path": "Financial Statements > Restated Consolidated Financial Information",
  "table_id": null,
  "cell_ref": null,
  "pdf_url": "/v1/filings/ver_waaree_drhp_v1/pdf#page=84",
  "page_image_url": "/v1/evidence/ev_waaree_rev_01/page-image"
}
```

### 3.5 Evidence Page Image Preview
- **Method & Path**: `GET /v1/evidence/{evidence_id}/page-image`
- **Response**: Binary PNG (`image/png`) rendered from the source PDF page with bounding box highlight. Returns 503 fallback if rendering libraries are uninstalled.

### 3.6 PDF Byte-Range Streaming
- **Method & Path**: `GET /v1/filings/{version_id}/pdf`
- **Headers Supported**: Standard HTTP `Range: bytes=start-end`
- **Response**:
  - `206 Partial Content` when `Range` header is present (with `Content-Range: bytes start-end/total` and `Accept-Ranges: bytes`).
  - `200 OK` when full file is requested.

---

## 4. Pipeline & Administration Endpoints

These endpoints govern document intake, text parsing, chunk indexing, extraction, validation, and human review.

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/v1/health` | System health for Database, Redis, and Neo4j |
| `POST` | `/v1/filings` | Multipart PDF upload and document registration |
| `POST` | `/v1/filings/json` | JSON document metadata registration |
| `GET` | `/v1/filings/{version_id}` | Filing version metadata and processing status |
| `POST` | `/v1/filings/{version_id}/parse` | Trigger Docling/OCR parsing task |
| `GET` | `/v1/filings/{version_id}/pages/{n}` | Page-level parsed blocks, reading order, and tables |
| `GET` | `/v1/filings/{version_id}/tables/{table_id}` | Structured Markdown & tabular cells |
| `POST` | `/v1/filings/{version_id}/index` | Trigger structure-aware chunking and vector/hybrid indexing |
| `POST` | `/v1/filings/{version_id}/extract` | Trigger candidate fact extraction (rules + LLM) |
| `POST` | `/v1/filings/{version_id}/validate` | Run 6-check deterministic validation engine on candidates |
| `GET` | `/v1/jobs/{job_id}` | Celery background job status |
| `GET` | `/v1/extraction-runs/{run_id}` | Extraction run metrics, model ID, and token usage |
| `POST` | `/v1/entities/resolve` | Batch resolution of entity mentions to canonical entities |
| `GET` | `/v1/entities/{entity_id}` | Entity detail with approved and pending aliases |
| `GET` | `/v1/entity-aliases` | Filter entity aliases by status (`PENDING`, `APPROVED`, `REJECTED`) |
| `POST` | `/v1/entity-aliases/{alias_id}/approve` | Approve alias and trigger graph re-indexing |
| `POST` | `/v1/entities/merge` | Merge two entities with complete audit log |
| `GET` | `/v1/facts/{fact_id}/validation` | Deterministic validation result checklist for a fact |
| `GET` | `/v1/review/items` | Filter review queue items (`OPEN`, `RESOLVED`, `IN_REVIEW`) |
| `GET` | `/v1/review/items/{review_id}` | Review item detail with fact, quote, check results, and entities |
| `POST` | `/v1/review/items/{review_id}/decision` | Submit reviewer action (`ACCEPT`, `REJECT`, `EDIT_AND_ACCEPT`) |
| `POST` | `/v1/review/sync` | Sync conflicting/flagged facts into review queue |
| `GET` | `/v1/debug/search` | Non-public hybrid dense+lexical RRF search debug endpoint |

---

## 5. Closed Relation Set & Ontological Invariants

Module 1 strictly limits extraction and projection to the following closed relation set:

### 5.1 Financial Metrics (Quantitative Facts)
- `REVENUE_FROM_OPERATIONS`: Primary top-line revenue.
- `PAT_NET_PROFIT`: Profit After Tax / Restated Net Profit.
- `EBITDA`: Operating earnings before interest, taxes, depreciation, and amortization.
- `TOTAL_ASSETS`: Total balance sheet assets.
- `NET_WORTH`: Total equity / shareholders' funds.
- `TOTAL_DEBT`: Long-term and short-term debt borrowings.

**Invariants**:
- Units canonicalized to `"INR Crore"` or `"INR Lakh"`.
- Must have valid fiscal period (e.g. `"FY2024"`) and basis (`"consolidated"` or `"standalone"`).
- Exact numerical digits must appear verbatim in the supporting evidence quote.

### 5.2 Corporate Structural & Governance Relations
- `PROMOTER_OF`: Subject must be `PERSON` or `COMPANY`; Object must be `COMPANY`.
- `SUBSIDIARY_OF`: Subject must be `COMPANY`; Object must be `COMPANY`.
- `JOINT_VENTURE_WITH`: Subject must be `COMPANY`; Object must be `COMPANY`.
- `KEY_MANAGEMENT_OF`: Subject must be `PERSON`; Object must be `COMPANY`.
- `AUDITOR_OF`: Subject must be `COMPANY` (accounting firm); Object must be `COMPANY`.
- `LENDER_TO`: Subject must be `COMPANY` (bank/NBFC); Object must be `COMPANY`.

**Invariants**:
- Cross-type constraint violations (e.g. a `PERSON` as a subsidiary) are strictly rejected by the M1.6 validation engine.
- Every accepted relation requires at least one supporting `Evidence` record with valid page number and verbatim quote.

---

## 6. Warnings and Error Codes

All client errors return HTTP 4xx or 5xx with machine-readable error codes:

| Error Code | HTTP Status | Meaning |
|---|---|---|
| `VALIDATION_ERROR` | 422 | Request body failed Pydantic schema validation |
| `FILE_NOT_FOUND` | 404 | Source PDF or page does not exist in storage |
| `ENTITY_NOT_FOUND` | 404 | Requested entity or company ID not found in database |
| `STALE_PROJECTION` | 200 (warning) | Graph outbox worker has pending events; graph lags behind SQL |
| `CONFLICT_DETECTED` | 409 / fact status | Different values reported across filing versions for identical key |
| `EVIDENCE_QUOTE_MISMATCH` | 422 | Extracted quote is not a verbatim substring of source chunk |
| `TYPE_CONSTRAINT_VIOLATION` | 422 | Relation violates ontological domain/range constraints |

---

## 7. Frozen State and Known Limitations

1. **Authentication** (updated for AUTH-2 to AUTH-5): every `/v1` route declares one access level (`public`, `require_user` or `require_admin`, in `app/api/deps_auth.py`). Pipeline writes, jobs, review and all `/v1/admin` routes are ADMIN only and take a JWT access token (`Authorization: Bearer`); the old shared admin token is gone. Public reads (companies, facts, graph, evidence, filings) need no account. `tests/api/test_route_protection.py` fails for a route without an approved level.
2. **Corpus Scope**: Pilot corpus encompasses 4 pilot energy companies (Waaree Energies, Premier Energies, Vikram Solar, SAEL Industries / Websol Energy System) with 47 verified gold benchmark items.
3. **Graph Storage**: Graph queries seamlessly support live Neo4j (`bolt://neo4j:7687`) with high-performance `InMemoryGraphStore` fallback for zero-network testing and single-node development.
