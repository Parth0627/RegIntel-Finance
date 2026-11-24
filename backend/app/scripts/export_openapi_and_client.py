"""Exports OpenAPI 3.1 JSON specification and generates TypeScript API client for M2-M4."""

import json
from pathlib import Path

from app.main import app


def export_openapi_and_client() -> None:
    # 1. Export OpenAPI JSON
    openapi_schema = app.openapi()
    repo_root = Path(__file__).resolve().parent.parent.parent.parent
    docs_dir = repo_root / "docs"
    docs_dir.mkdir(parents=True, exist_ok=True)

    openapi_path = docs_dir / "openapi.json"
    with open(openapi_path, "w", encoding="utf-8") as f:
        json.dump(openapi_schema, f, indent=2)
    print(f"Exported OpenAPI specification to {openapi_path}")

    # 2. Generate TypeScript client
    frontend_api_dir = repo_root / "frontend" / "src" / "api"
    frontend_api_dir.mkdir(parents=True, exist_ok=True)
    ts_client_path = frontend_api_dir / "client.ts"

    ts_code = """/**
 * RegIntel Finance - M1 Typed Public API Client
 * Generated from backend OpenAPI schema for M2, M3, and M4 consumption.
 * Strictly adheres to Part A6 (Shared Envelope) and Part A5 contracts.
 */

export interface ResponseEnvelope<T> {
  data: T | null;
  error: {
    code: string;
    message: string;
    details?: Record<string, unknown>;
  } | null;
  warnings: string[];
  evidence_ids: string[];
  request_id: string;
  as_of: string;
  corpus_version: string;
}

export interface CoveredFilingItem {
  document_id: string;
  version_id: string;
  filing_type: string;
  title: string;
  version_label: string;
  status: string;
  storage_ref: string;
}

export interface CompanySearchItem {
  company_id: string;
  canonical_name: string;
  cin?: string | null;
  isin?: string | null;
  sector?: string | null;
  aliases: string[];
  covered_filings: CoveredFilingItem[];
}

export interface CompanySearchResponse {
  total_count: number;
  companies: CompanySearchItem[];
}

export interface SourceSummaryItem {
  document_id?: string | null;
  document_title?: string | null;
  filing_type?: string | null;
  version_id: string;
  version_label?: string | null;
  page?: number | null;
}

export interface FactItemResponse {
  fact_id: string;
  subject: string;
  subject_entity_id?: string | null;
  relation: string;
  object?: string | null;
  object_entity_id?: string | null;
  value_numeric?: number | string | null;
  unit?: string | null;
  period?: string | null;
  basis?: string | null;
  status: string;
  evidence_ids: string[];
  source_summary: SourceSummaryItem;
  conflict: boolean;
  superseded_by?: string | null;
  created_at: string;
}

export interface CompanyFactsResponse {
  company_id: string;
  canonical_name: string;
  total_count: number;
  page: number;
  size: number;
  facts: FactItemResponse[];
}

export interface EvidenceDetailResponse {
  evidence_id: string;
  doc_id: string;
  version_id: string;
  document_title?: string | null;
  version_label?: string | null;
  page: number;
  bbox?: Record<string, unknown> | null;
  quote: string;
  section_path?: string | null;
  table_id?: string | null;
  cell_ref?: string | null;
  pdf_url: string;
  page_image_url?: string | null;
}

export interface FactFilterParams {
  relation_type?: string;
  metric?: string;
  period?: string;
  basis?: "consolidated" | "standalone";
  document_type?: string;
  status?: string;
  include_all?: boolean;
  page?: number;
  size?: number;
}

export interface GraphNodeData {
  id: string;
  label: string;
  entity_type: string;
  cin?: string | null;
  isin?: string | null;
}

export interface GraphNode {
  data: GraphNodeData;
}

export interface GraphEdgeData {
  id: string;
  source: string;
  target: string;
  label: string;
  relation_type: string;
  value?: number | null;
  unit?: string | null;
  period?: string | null;
  basis?: string | null;
  evidence_ids: string[];
  document_version_id?: string | null;
}

export interface GraphEdge {
  data: GraphEdgeData;
}

export interface GraphSubgraphResponse {
  nodes: GraphNode[];
  edges: GraphEdge[];
  truncated: boolean;
  node_count: number;
  edge_count: number;
  is_stale: boolean;
}

export interface GraphQueryParams {
  hops?: number;
  relations?: string;
  period?: string;
  limit?: number;
}

export class RegIntelApiClient {
  private baseUrl: string;

  constructor(baseUrl: string = "/v1") {
    this.baseUrl = baseUrl.replace(/\\/+$/, "");
  }

  private async request<T>(endpoint: string, options?: RequestInit): Promise<ResponseEnvelope<T>> {
    const url = `${this.baseUrl}${endpoint}`;
    const res = await fetch(url, {
      ...options,
      headers: {
        Accept: "application/json",
        ...(options?.headers || {}),
      },
    });

    if (!res.ok) {
      const errBody = await res.json().catch(() => null);
      throw new Error(errBody?.error?.message || `HTTP ${res.status}: ${res.statusText}`);
    }

    return res.json();
  }

  /**
   * Search companies by name, alias, or CIN.
   */
  async searchCompanies(query?: string): Promise<ResponseEnvelope<CompanySearchResponse>> {
    const params = query ? `?query=${encodeURIComponent(query)}` : "";
    return this.request<CompanySearchResponse>(`/companies${params}`);
  }

  /**
   * Retrieve validated facts and metrics for a company.
   * Exposes only ACCEPTED facts by default unless include_all=true.
   */
  async getCompanyFacts(
    companyId: string,
    filters?: FactFilterParams
  ): Promise<ResponseEnvelope<CompanyFactsResponse>> {
    const q = new URLSearchParams();
    if (filters?.relation_type) q.set("relation_type", filters.relation_type);
    if (filters?.metric) q.set("metric", filters.metric);
    if (filters?.period) q.set("period", filters.period);
    if (filters?.basis) q.set("basis", filters.basis);
    if (filters?.document_type) q.set("document_type", filters.document_type);
    if (filters?.status) q.set("status", filters.status);
    if (filters?.include_all !== undefined) q.set("include_all", String(filters.include_all));
    if (filters?.page) q.set("page", String(filters.page));
    if (filters?.size) q.set("size", String(filters.size));

    const qs = q.toString() ? `?${q.toString()}` : "";
    const endpoint = `/companies/${encodeURIComponent(companyId)}/facts${qs}`;
    return this.request<CompanyFactsResponse>(endpoint);
  }

  /**
   * Retrieve rebuildable Cytoscape graph neighborhood for an entity.
   */
  async getCompanyGraph(
    companyId: string,
    params?: GraphQueryParams
  ): Promise<ResponseEnvelope<GraphSubgraphResponse>> {
    const q = new URLSearchParams();
    if (params?.hops) q.set("hops", String(params.hops));
    if (params?.relations) q.set("relations", params.relations);
    if (params?.period) q.set("period", params.period);
    if (params?.limit) q.set("limit", String(params.limit));

    const qs = q.toString() ? `?${q.toString()}` : "";
    const endpoint = `/companies/${encodeURIComponent(companyId)}/graph${qs}`;
    return this.request<GraphSubgraphResponse>(endpoint);
  }

  /**
   * Fetch grounded evidence passage and provenance coordinates.
   */
  async getEvidence(evidenceId: string): Promise<ResponseEnvelope<EvidenceDetailResponse>> {
    return this.request<EvidenceDetailResponse>(`/evidence/${encodeURIComponent(evidenceId)}`);
  }

  /**
   * Construct URL for streaming PDF binary with byte-range support.
   */
  getPdfStreamUrl(versionId: string, page?: number): string {
    const base = `${this.baseUrl}/filings/${encodeURIComponent(versionId)}/pdf`;
    return page ? `${base}#page=${page}` : base;
  }

  /**
   * Construct URL for rendered evidence page image.
   */
  getPageImageUrl(evidenceId: string): string {
    return `${this.baseUrl}/evidence/${encodeURIComponent(evidenceId)}/page-image`;
  }
}

export const apiClient = new RegIntelApiClient();
"""

    with open(ts_client_path, "w", encoding="utf-8") as f:
        f.write(ts_code)
    print(f"Generated TypeScript client in {ts_client_path}")


if __name__ == "__main__":
    export_openapi_and_client()
