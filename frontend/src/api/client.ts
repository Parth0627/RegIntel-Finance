import { ADMIN_TOKEN } from './adminAuth';
/**
 * RegIntel Finance - M1 Typed Public API Client
 * Generated from backend OpenAPI schema for M2, M3, and M4 consumption.
 * Strictly adheres to Part A6 (Shared Envelope) and Part A5 contracts.
 */

export interface ResponseEnvelope<T> {
  status?: string;
  schema_version?: string;
  data: T | null;
  error: {
    code: string;
    message: string;
    details?: Record<string, unknown>;
  } | null;
  warnings: Array<{ code: string; message: string }> | string[];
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
  sector_group?: string | null;
  coverage_state?: 'VERIFIED' | 'AUTO_EXTRACTED' | 'INGESTING' | 'NOT_INGESTED';
  filing_count?: number;
  accepted_fact_count?: number;
  edge_count?: number;
  last_updated?: string | null;
  verification_date?: string | null;
  aliases: string[];
  covered_filings: CoveredFilingItem[];
}

export interface CompanyCoverageResponse {
  company_id: string;
  canonical_name: string;
  cin?: string | null;
  isin?: string | null;
  sector_group?: string | null;
  coverage_state: 'VERIFIED' | 'AUTO_EXTRACTED' | 'INGESTING' | 'NOT_INGESTED';
  filing_count: number;
  accepted_fact_count: number;
  edge_count: number;
  human_reviewed_fact_count: number;
  last_updated?: string | null;
  verification_date?: string | null;
}

export interface IngestionRequestResponse {
  request_id: string;
  company_id: string;
  canonical_name?: string | null;
  cin?: string | null;
  requested_by?: string | null;
  notes?: string | null;
  status: string;
  created_at: string;
}

export interface AdminCompanyCoverageItem {
  company_id: string;
  canonical_name: string;
  /** False when the company is hidden from customer pages */
  is_active?: boolean;
  cin?: string | null;
  sector_group?: string | null;
  coverage_state: string;
  pipeline_stage: string;
  filings_count: number;
  candidate_count: number;
  accepted_count: number;
  needs_review_count: number;
  rejected_count: number;
  last_updated?: string | null;
}

export interface AdminCoverageResponse {
  total_companies: number;
  companies: AdminCompanyCoverageItem[];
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
  subject_mention?: string | null;
  relation: string;
  object?: string | null;
  object_entity_id?: string | null;
  object_mention?: string | null;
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
  basis?: 'consolidated' | 'standalone';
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

  constructor(baseUrl: string = '/v1') {
    this.baseUrl = baseUrl.replace(/\/+$/, '');
  }

  private async request<T>(endpoint: string, options?: RequestInit): Promise<ResponseEnvelope<T>> {
    const url = `${this.baseUrl}${endpoint}`;
    const res = await fetch(url, {
      ...options,
      headers: {
        Accept: 'application/json',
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
   * Search companies by name, alias, CIN, or sector.
   */
  async searchCompanies(query?: string): Promise<ResponseEnvelope<CompanySearchResponse>> {
    const params = query ? `?query=${encodeURIComponent(query)}` : '';
    return this.request<CompanySearchResponse>(`/companies${params}`);
  }

  /**
   * Retrieve company coverage state and review timestamps.
   */
  async getCompanyCoverage(companyId: string): Promise<ResponseEnvelope<CompanyCoverageResponse>> {
    return this.request<CompanyCoverageResponse>(`/companies/${encodeURIComponent(companyId)}/coverage`);
  }

  /**
   * Request human ingestion for an uningested company.
   */
  async requestIngestion(
    companyId: string,
    notes?: string
  ): Promise<ResponseEnvelope<IngestionRequestResponse>> {
    return this.request<IngestionRequestResponse>('/ingestion-requests', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ company_id: companyId, notes }),
    });
  }

  /**
   * Admin coverage matrix of all registered companies.
   */
  async getAdminCoverage(adminToken: string = ADMIN_TOKEN): Promise<ResponseEnvelope<AdminCoverageResponse>> {
    return this.request<AdminCoverageResponse>('/admin/coverage', {
      headers: { Authorization: `Bearer ${adminToken}` },
    });
  }

  /**
   * Admin list of ingestion requests.
   */
  async getAdminIngestionRequests(adminToken: string = ADMIN_TOKEN): Promise<ResponseEnvelope<IngestionRequestResponse[]>> {
    return this.request<IngestionRequestResponse[]>('/admin/ingestion-requests', {
      headers: { Authorization: `Bearer ${adminToken}` },
    });
  }

  /**
   * Admin filing upload & pipeline execution.
   */
  async submitAdminIngest(formData: FormData, adminToken: string = ADMIN_TOKEN): Promise<ResponseEnvelope<any>> {
    const url = `${this.baseUrl}/admin/ingest`;
    const res = await fetch(url, {
      method: 'POST',
      headers: {
        Accept: 'application/json',
        Authorization: `Bearer ${adminToken}`,
      },
      body: formData,
    });
    if (!res.ok) {
      const errBody = await res.json().catch(() => null);
      throw new Error(errBody?.error?.message || `HTTP ${res.status}: ${res.statusText}`);
    }
    return res.json();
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
    if (filters?.relation_type) q.set('relation_type', filters.relation_type);
    if (filters?.metric) q.set('metric', filters.metric);
    if (filters?.period) q.set('period', filters.period);
    if (filters?.basis) q.set('basis', filters.basis);
    if (filters?.document_type) q.set('document_type', filters.document_type);
    if (filters?.status) q.set('status', filters.status);
    if (filters?.include_all !== undefined) q.set('include_all', String(filters.include_all));
    if (filters?.page) q.set('page', String(filters.page));
    if (filters?.size) q.set('size', String(filters.size));

    const qs = q.toString() ? `?${q.toString()}` : '';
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
    if (params?.hops) q.set('hops', String(params.hops));
    if (params?.relations) q.set('relations', params.relations);
    if (params?.period) q.set('period', params.period);
    if (params?.limit) q.set('limit', String(params.limit));

    const qs = q.toString() ? `?${q.toString()}` : '';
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

  // =================== MODULE 2 MARKET & COMPARISON APIS ===================

  /**
   * Search instrument universe (Nifty 500, Smallcap 250, Microcap 250).
   */
  async searchInstruments(params?: {
    query?: string;
    sector?: string;
    size_bucket?: string;
    limit?: number;
    /** Only the demo set: stocks with verified filing data (the 33 companies) */
    demoSet?: boolean;
  }): Promise<ResponseEnvelope<InstrumentItem[]>> {
    const q = new URLSearchParams();
    if (params?.query) q.set('query', params.query);
    if (params?.demoSet) q.set('demo_set', 'true');
    if (params?.sector) q.set('sector', params.sector);
    if (params?.size_bucket) q.set('size_bucket', params.size_bucket);
    if (params?.limit) q.set('limit', String(params.limit));

    const qs = q.toString() ? `?${q.toString()}` : '';
    return this.request<InstrumentItem[]>(`/instruments${qs}`);
  }

  /**
   * Retrieve single instrument by ID or symbol.
   */
  async getInstrument(id: string): Promise<ResponseEnvelope<InstrumentItem>> {
    return this.request<InstrumentItem>(`/instruments/${encodeURIComponent(id)}`);
  }

  /**
   * Compare 2 to 5 instruments parameter-by-parameter.
   */
  async compare(req: {
    instrument_ids: string[];
    tier?: 'BEGINNER' | 'EXPERT';
    metric_ids?: string[] | null;
    as_of?: string | null;
  }): Promise<ResponseEnvelope<CompareResponseData>> {
    const res = await fetch(`${this.baseUrl}/compare`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(req),
    });
    if (!res.ok) {
      const errBody = await res.json().catch(() => null);
      throw new Error(errBody?.error?.message || `HTTP ${res.status}`);
    }
    return res.json();
  }

  /**
   * Generate verified LLM summary for comparison.
   */
  async getCompareSummary(req: {
    instrument_ids: string[];
    tier?: 'BEGINNER' | 'EXPERT';
    force_refresh?: boolean;
  }): Promise<ResponseEnvelope<SummaryResponseData>> {
    const res = await fetch(`${this.baseUrl}/compare/summary`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(req),
    });
    if (!res.ok) {
      const errBody = await res.json().catch(() => null);
      throw new Error(errBody?.error?.message || `HTTP ${res.status}`);
    }
    return res.json();
  }

  /**
   * Retrieve date-aligned rebased price series.
   */
  async getComparePrices(instrumentIds: string[], range: string = '1Y'): Promise<ResponseEnvelope<ComparePricesResponseData>> {
    const q = new URLSearchParams();
    instrumentIds.forEach((id) => q.append('instrument_ids', id));
    q.set('range', range);
    return this.request<ComparePricesResponseData>(`/compare/prices?${q.toString()}`);
  }

  /**
   * Retrieve standardized shareholding pattern.
   */
  async getCompareShareholding(instrumentIds: string[]): Promise<ResponseEnvelope<CompareShareholdingResponseData>> {
    const q = new URLSearchParams();
    instrumentIds.forEach((id) => q.append('instrument_ids', id));
    return this.request<CompareShareholdingResponseData>(`/compare/shareholding?${q.toString()}`);
  }

  /**
   * Query company SEBI filings via Graph-Augmented RAG.
   */
  async queryChat(req: {
    question: string;
    company_ids?: string[];
    filters?: { period?: string; basis?: string; doc_type?: string };
    ablation_mode?: string;
  }): Promise<ResponseEnvelope<ChatQueryResponseData>> {
    const res = await fetch(`${this.baseUrl}/chat/query`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(req),
    });
    if (!res.ok) {
      const errBody = await res.json().catch(() => null);
      throw new Error(errBody?.error?.message || `HTTP ${res.status}`);
    }
    return res.json();
  }

  // =================== MODULE 2.7 MARKET DASHBOARD APIS ===================

  /**
   * Retrieve baseline market status and index overview (Nifty 50, Smallcap 250, Sensex).
   */
  async getMarketOverview(): Promise<ResponseEnvelope<MarketOverviewResponseData>> {
    return this.request<MarketOverviewResponseData>('/market/overview');
  }

  /**
   * Market open/closed (NSE calendar), real-price freshness and data-source health.
   */
  async getMarketDataStatus(): Promise<ResponseEnvelope<MarketDataStatus>> {
    return this.request<MarketDataStatus>('/market/status');
  }

  /**
   * Admin: recent price-provider runs plus current status.
   */
  async getAdminMarketRuns(adminToken: string, limit = 20): Promise<ResponseEnvelope<AdminMarketRunsResponse>> {
    return this.request<AdminMarketRunsResponse>(`/admin/market/runs?limit=${limit}`, {
      headers: { Authorization: `Bearer ${adminToken}` },
    });
  }

  /**
   * Admin: start an idempotent price refresh (optionally for specific symbols).
   */
  async startAdminMarketRefresh(
    adminToken: string,
    symbols?: string[]
  ): Promise<ResponseEnvelope<{ status: string; symbols?: string[] | null }>> {
    return this.request<{ status: string; symbols?: string[] | null }>('/admin/market/refresh', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${adminToken}` },
      body: JSON.stringify(symbols && symbols.length ? { symbols } : {}),
    });
  }

  /**
   * Retrieve sector median performance grouped by industry sector.
   */
  async getMarketSectors(
    universe: string = 'nifty500',
    window: string = '1D'
  ): Promise<ResponseEnvelope<SectorsResponseData>> {
    const q = new URLSearchParams({ universe, window });
    return this.request<SectorsResponseData>(`/market/sectors?${q.toString()}`);
  }

  /**
   * Retrieve top gainers and decliners with bottom-20% liquidity filter.
   */
  async getMarketMovers(
    universe: string = 'smallcap250',
    window: string = '1D',
    minTradedValue?: number
  ): Promise<ResponseEnvelope<MarketMoversResponseData>> {
    const q = new URLSearchParams({ universe, window });
    if (minTradedValue !== undefined) q.set('min_traded_value', String(minTradedValue));
    return this.request<MarketMoversResponseData>(`/market/movers?${q.toString()}`);
  }
}

// M2 Interfaces
export interface InstrumentItem {
  instrument_id: string;
  symbol: string;
  exchange: string;
  isin: string;
  name: string;
  sector: string | null;
  industry: string | null;
  size_bucket: string;
  is_active: boolean;
  has_filing_evidence?: boolean;
  /** Shared sector group, the same one used on every screen. */
  sector_group?: string;
  /** Registry company this stock is linked to, if any. */
  registry_company?: string | null;
  /** True when verified facts exist from the company's own filings. */
  has_filing_data?: boolean;
  /** Filing types those facts come from, e.g. ["RHP"] or ["ANNUAL_REPORT"]. */
  filing_types?: string[];
  /** Readable labels for filing_types, e.g. ["Annual report"]. */
  filing_labels?: string[];
  verified_fact_count?: number;
  coverage?: {
    has_prices: boolean;
    has_fundamentals: boolean;
    has_filing_evidence: boolean;
    freshness: string;
  };
}

export interface ValueObject {
  value: number | null;
  unit: string | null;
  period: string | null;
  basis: string | null;
  as_of: string | null;
  source_name: string;
  provenance_class: 'FILING_VERIFIED' | 'PROVIDER_REPORTED' | 'DERIVED' | 'CSV_IMPORTED' | 'SYNTHETIC';
  evidence_ids: string[];
  input_value_ids: string[];
  quality_flags: string[];
  reason: string | null;
}

export interface MetricLeader {
  instrument_id: string;
  label: string;
  note: string;
}

export interface ComparisonMetricRow {
  metric_id: string;
  /** Older field; the API sends plain_label and expert_label. */
  name?: string;
  plain_label?: string;
  expert_label?: string;
  category: string;
  unit: string;
  direction: 'HIGHER_FAVOURABLE' | 'LOWER_FAVOURABLE' | 'NEUTRAL';
  status: 'OK' | 'PARTIAL' | 'UNAVAILABLE';
  explanation: string;
  expert_note?: string;
  values: Record<string, ValueObject>;
  leader: MetricLeader | null;
}

export interface ComparedInstrumentHeader {
  instrument_id: string;
  name: string;
  symbol: string;
  sector: string | null;
  size_bucket: string;
  coverage_pct?: number;
  metric_coverage_pct?: number;
  exchange: string;
}

export interface CompareResponseData {
  tier: 'BEGINNER' | 'EXPERT';
  as_of: string;
  instruments: ComparedInstrumentHeader[];
  metric_rows: ComparisonMetricRow[];
  warnings: Array<{ code: string; message: string }>;
  legal_disclaimer: string;
}

export interface PriceSeriesPoint {
  date: string;
  rebased_price: number;
  raw_close?: number;
}

export interface RebasedPricePoint {
  trade_date: string;
  rebased_prices: Record<string, number | string | null>;
  pct_return?: Record<string, number | string | null>;
  rebased_ohlc?: Record<string, [number, number, number, number] | null>;
  raw_close?: Record<string, number | string | null>;
  raw_ohlc?: Record<string, [number, number, number, number] | null>;
}

export interface ComparePricesResponseData {
  instruments?: ComparedInstrumentHeader[];
  base_date: string;
  end_date?: string;
  requested_range?: string;
  requested_start?: string;
  trading_days?: number;
  source?: string;
  source_name?: string;
  notes?: string[];
  points?: RebasedPricePoint[];
  series?: Record<string, PriceSeriesPoint[]>;
  adjusted?: boolean;
  adjusted_notice?: string;
  range?: string;
  as_of?: string;
  legal_disclaimer?: string;
}

export interface ShareholdingItem {
  instrument_id: string;
  symbol: string;
  name: string;
  quarter_end?: string | null;
  promoter_pct?: ValueObject;
  fii_pct?: ValueObject;
  dii_pct?: ValueObject;
  public_pct?: ValueObject;
  pledged_pct?: ValueObject;
  num_shareholders?: ValueObject;
  // Optional convenience fields
  promoter?: number | null;
  fii?: number | null;
  dii?: number | null;
  public_holding?: number | null;
  pledged?: number | null;
  as_of?: string | null;
  provenance?: string;
  source_name?: string;
}

export interface CompareShareholdingResponseData {
  items?: ShareholdingItem[];
  instruments?: Record<string, ShareholdingItem>;
  as_of?: string;
  /** Explains why shareholding is not shown (no verified source connected yet). */
  notice?: string | null;
}

export interface SummaryBullet {
  text: string;
  value_ids: string[];
  instrument_ids: string[];
}

export interface SummarySection {
  key: string;
  title: string;
  bullets: SummaryBullet[];
}

export interface SimpleTakeaway {
  text: string;
  plain_meaning?: string | null;
  metric_id?: string | null;
  term_id?: string | null;
  value_ids: string[];
}

export interface LlmSummaryPayload {
  sections: SummarySection[];
  beginner_summary: SummaryBullet[];
  expert_summary: SummaryBullet[];
  data_gaps: string[];
  lead_sentence?: string | null;
  simple_takeaways?: SimpleTakeaway[];
  suggested_questions?: string[];
}

export interface SummaryResponseData {
  summary: LlmSummaryPayload;
  fact_pack_hash: string;
  generated_by: string;
  source_path: string;
  model_id: string;
  cached: boolean;
  disclaimer: string;
  ai_notice: string;
  data_origin?: 'DEMO' | 'REAL';
  as_of: string;
  value_refs?: Record<string, SummaryValueRef>;
}

/** Stored details behind a summary marker such as [v11] (no URLs: shown in-app only). */
export interface SummaryValueRef {
  value_id: string;
  metric_id: string;
  metric_name: string;
  expert_label?: string | null;
  instrument_id: string;
  company: string;
  value: number | string | null;
  display_value: string;
  unit: string | null;
  period: string | null;
  as_of: string | null;
  source_name: string | null;
  provenance_class: string;
  evidence_ids: string[];
  quality_flags: string[];
  reason: string | null;
}

export interface ChatCitation {
  evidence_id: string;
  document_id: string | null;
  version_id: string | null;
  page_number: number;
  quote: string;
  section_title: string | null;
  url: string | null;
}

export interface RelatedEntity {
  entity_id: string;
  canonical_name: string;
  relation_type: string;
}

export interface ChatQueryResponseData {
  route: string;
  answer: string;
  citations: ChatCitation[];
  related_entities: RelatedEntity[];
  suggested_followups: string[];
  warnings: Array<{ code: string; message: string }>;
}

// M2.7 Market Dashboard Interfaces
export interface MarketStatus {
  is_open: boolean;
  status_text: string;
  as_of: string;
  last_eod: string;
}

export interface IndexOverview {
  symbol: string;
  name: string;
  level: number | null;
  change_1d: number | null;
  change_1w: number | null;
  change_1m: number | null;
  change_1y: number | null;
  available?: boolean;
  as_of_date?: string | null;
  source?: string | null;
  note?: string | null;
}

export interface DataProviderChip {
  name: string;
  label: string;
  role: 'primary' | 'fallback';
  state: 'green' | 'amber' | 'grey';
  reason: string;
  configured: boolean;
  last_run_at: string | null;
  last_run_ok: boolean | null;
  last_rows: number | null;
  last_error: string | null;
  last_success_at: string | null;
}

export interface MarketDataStatus {
  now_ist: string;
  market_open: boolean;
  market_status_text: string;
  last_completed_trading_day: string;
  prices_as_of: string | null;
  trading_days_behind: number;
  is_stale: boolean;
  holiday_calendar_loaded: boolean;
  scheduler_enabled: boolean;
  providers: DataProviderChip[];
}

export interface ProviderRunRecord {
  run_id: string;
  provider: string;
  started: string | null;
  finished: string | null;
  duration_seconds: number | null;
  ok: boolean;
  rows: number;
  error: string | null;
}

export interface AdminMarketRunsResponse {
  status: MarketDataStatus;
  runs: ProviderRunRecord[];
  refresh_running: boolean;
}

export interface MarketOverviewResponseData {
  market_status: MarketStatus;
  indices: IndexOverview[];
  as_of: string;
  data_version: string;
}

export interface SectorPerformance {
  sector: string;
  constituent_count: number;
  median_return: number;
  mean_return: number;
  positive_count: number;
  negative_count: number;
}

export interface SectorsResponseData {
  universe: string;
  window: string;
  sectors: SectorPerformance[];
  as_of: string;
  data_version: string;
}

export interface StockMover {
  instrument_id: string;
  symbol: string;
  name: string;
  sector: string | null;
  size_bucket: string;
  return_pct: number;
  avg_traded_value_cr: number;
  last_price: number;
  is_covered: boolean;
}

export interface MarketMoversResponseData {
  universe: string;
  window: string;
  min_traded_value_cr: number;
  liquidity_filter_note: string;
  gainers: StockMover[];
  decliners: StockMover[];
  total_universe_count: number;
  filtered_count: number;
  as_of: string;
  data_version: string;
}

export const apiClient = new RegIntelApiClient();
