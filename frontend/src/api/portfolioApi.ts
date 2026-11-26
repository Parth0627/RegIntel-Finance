/**
 * Virtual Portfolio Simulation API Client (Module 4).
 * Connects to M4.1-M4.4b backend endpoints with typed ResponseEnvelope handling.
 */

export interface ResponseEnvelope<T> {
  status: 'ok' | 'error' | 'partial';
  data: T | null;
  error: {
    code: string;
    message: string;
    details?: Record<string, unknown>;
  } | null;
  warnings?: Array<{ code: string; message: string }> | string[];
  request_id?: string;
  as_of?: string;
}

export interface HoldingItem {
  symbol: string;
  quantity: number;
  total_cost: number;
  avg_cost: number;
}

export interface Portfolio {
  portfolio_id: string;
  owner_session_id: string;
  base_currency: string;
  starting_cash: number;
  cash: number;
  created_at: string;
  version: number;
  holdings: HoldingItem[];
}

export interface OrderItem {
  order_id: string;
  portfolio_id: string;
  client_order_id: string;
  symbol: string;
  side: 'BUY' | 'SELL';
  quantity: number;
  execution_price: number | null;
  fee: number;
  status: 'FILLED' | 'REJECTED';
  reject_reason: string | null;
  quote_id: string | null;
  quote_date: string;
  created_at: string;
}

export interface OrderPreview {
  symbol: string;
  side: 'BUY' | 'SELL';
  quantity: number;
  as_of_date: string;
  price: number | null;
  quote_id: string | null;
  quote_date: string | null;
  source: string;
  fee: number;
  gross_amount: number;
  net_amount: number;
  cash_before: number;
  cash_after: number;
  holding_qty_before: number;
  holding_qty_after: number;
  is_executable: boolean;
  reject_reason: string | null;
  is_stale: boolean;
  warnings: string[];
}

export interface HoldingAnalytics {
  symbol: string;
  quantity: number;
  avg_cost: number;
  last_price: number | null;
  total_cost: number;
  market_value: number;
  unrealized_pnl: number;
  unrealized_pnl_pct: number;
  allocation_pct: number;
  quote_date: string;
  is_stale: boolean;
}

export interface AllocationItem {
  asset_type: 'CASH' | 'EQUITY';
  /** CASH or the ticker symbol (the API field) */
  asset_name?: string;
  /** Older name of the same field, kept for recorded test data */
  symbol?: string;
  market_value: number;
  weight_pct: number;
}

export interface EquityCurvePoint {
  date: string;
  equity: number;
  cash: number;
  invested_value: number;
  daily_return_pct: number | null;
  peak_equity: number;
  drawdown_pct: number;
  snapshot_version: string;
}

export interface StatisticItem {
  value: number | null;
  status: 'AVAILABLE' | 'UNAVAILABLE';
  reason: string | null;
  assumption: string | null;
}

export interface PortfolioAnalytics {
  portfolio_id: string;
  as_of_date: string;
  starting_cash: number;
  current_cash: number;
  invested_value: number;
  total_equity: number;
  total_return_amount: number;
  total_return_pct: number;
  max_drawdown_pct: number;
  annualized_volatility: StatisticItem;
  allocation: AllocationItem[];
  holdings: HoldingAnalytics[];
  equity_curve: EquityCurvePoint[];
  warnings: string[];
}

export interface ValueObject {
  value: number | null;
  unit: string | null;
  formatted?: string;
  source_name?: string;
  reason?: string | null;
}

export interface BenchmarkComparison {
  benchmark_symbol: string;
  portfolio_return_pct: ValueObject;
  benchmark_return_pct: ValueObject;
  excess_return_pct: ValueObject;
  status: string;
  reason: string | null;
}

export interface BehaviourAnalytics {
  portfolio_id: string;
  period_from: string;
  period_to: string;
  base_currency: string;
  concentration: {
    max_single_position_weight: ValueObject;
    top_1_weight: ValueObject;
    top_3_weight: ValueObject;
    herfindahl_index: ValueObject;
    days_above_50pct_single_stock: ValueObject;
    cash_drag_pct: ValueObject;
    daily_holding_weights?: Array<{
      date: string;
      equity: number;
      cash_weight_pct: number;
      stock_weights_pct: Record<string, number>;
    }>;
  };
  trading_activity: {
    trade_count: ValueObject;
    total_traded_value: ValueObject;
    turnover: ValueObject;
    total_fees: ValueObject;
    fee_drag_pct: ValueObject;
  };
  holding_periods: {
    avg_holding_days_closed: ValueObject;
    median_holding_days_closed: ValueObject;
    open_lots: Array<{
      order_id: string;
      symbol: string;
      acquisition_date: string;
      original_qty: number;
      remaining_qty: number;
      age_days: number;
      cost_basis: number;
    }>;
  };
  outcomes: {
    realized_pnl: ValueObject;
    unrealized_pnl: ValueObject;
    win_rate_pct: ValueObject;
    avg_win_amount: ValueObject;
    avg_loss_amount: ValueObject;
    largest_single_stock_contribution: ValueObject;
  };
  drawdown_timing: {
    peak_date: string | null;
    trough_date: string | null;
    trough_drawdown_pct: ValueObject;
    recovery_date: string | null;
    drawdown_duration_days: number | null;
    is_recovered: boolean;
  };
  day_extremes: {
    best_day_date: string | null;
    best_day_return_pct: ValueObject;
    worst_day_date: string | null;
    worst_day_return_pct: ValueObject;
  };
  benchmark: BenchmarkComparison;
  citations: Record<string, {
    tag: string;
    label: string;
    value: string | number | null;
    unit: string | null;
    source: string;
  }>;
  warnings: string[];
}

export interface DebriefBullet {
  text: string;
  value_ids: string[];
}

export interface DebriefSection {
  key: string;
  title: string;
  bullets: DebriefBullet[];
}

export interface LearningPoint {
  term_id: string;
  text: string;
  value_ids: string[];
}

export interface DebriefContent {
  sections: DebriefSection[];
  learning_points: LearningPoint[];
  beginner_summary: DebriefBullet[];
  expert_summary: DebriefBullet[];
  data_gaps: string[];
}

export interface SessionFactPack {
  schema_version: string;
  hashed_user_id: string;
  portfolio_id: string;
  tier: string;
  period: { from: string; to: string };
  settings: Record<string, unknown>;
  headline_analytics: Record<string, unknown>;
  behaviour_metrics: Record<string, unknown>;
  largest_trades: Array<Record<string, unknown>>;
  largest_positions: Array<Record<string, unknown>>;
  data_gaps: string[];
  allowed_glossary_terms: string[];
  citations: Record<string, unknown>;
}

export interface SessionDebrief {
  debrief_id: string;
  portfolio_id: string;
  user_id: string;
  pack_hash: string;
  tier: string;
  content: DebriefContent;
  source_path: string;
  model_id: string;
  prompt_version: string;
  created_at: string;
  educational_disclaimer: string;
  ai_notice: string;
  as_of: string;
  what_was_sent: SessionFactPack;
}

export interface SessionDebriefSummary {
  debrief_id: string;
  portfolio_id: string;
  tier: string;
  source_path: string;
  model_id: string;
  created_at: string;
}

export interface DecisionSnapshotItem {
  snapshot_id: string;
  order_id: string;
  portfolio_id: string;
  symbol: string;
  side: 'BUY' | 'SELL';
  quantity: number;
  reasons: string[];
  planned_holding_period: string | null;
  private_note: string | null;
  price_at_order: number;
  as_of_date: string;
  preview_metrics: Record<string, unknown>;
  weight_before_pct: number;
  weight_after_pct: number;
  cash_before: number;
  cash_after: number;
  created_at: string;
}

export interface InstrumentItem {
  instrument_id: string;
  symbol: string;
  name: string;
  isin: string;
  sector?: string | null;
  exchange?: string;
}

export interface HoldingContributionItem {
  symbol: string;
  company_name: string | null;
  start_weight_pct: ValueObject;
  end_weight_pct: ValueObject;
  avg_weight_pct: ValueObject;
  stock_return_pct: ValueObject;
  contribution_pct: ValueObject;
  plain_reading: string;
}

export interface MarketMoveSplitItem {
  symbol: string;
  is_portfolio: boolean;
  beta: ValueObject;
  beta_observations: number;
  beta_window_days: number;
  benchmark_return_pct: ValueObject;
  market_explained_pct: ValueObject;
  stock_own_pct: ValueObject;
  is_available: boolean;
  unavailable_reason: string | null;
  plain_reading: string;
}

export interface BenchmarkDecomposition {
  portfolio_return_pct: ValueObject;
  benchmark_return_pct: ValueObject;
  total_difference_pct: ValueObject;
  cash_impact_pct: ValueObject;
  cash_impact_type: 'CASH_DRAG' | 'CASH_CUSHION' | 'NEUTRAL';
  fee_drag_pct: ValueObject;
  stock_selection_timing_pct: ValueObject;
  plain_reading: string;
}

export interface BaselinePoint {
  date: string;
  portfolio_equity: number;
  nifty_equity: number | null;
  first_buys_equity: number | null;
  cash_equity: number;
}

export interface BaselineComparison {
  first_trade_date: string | null;
  portfolio_return_pct: ValueObject;
  nifty_return_pct: ValueObject;
  first_buys_return_pct: ValueObject;
  cash_return_pct: ValueObject;
  later_trading_impact_pct: ValueObject;
  plain_reading: string;
  series: BaselinePoint[];
}

export interface PortfolioAttribution {
  portfolio_id: string;
  owner_session_id: string;
  base_currency: string;
  window_from: string;
  window_to: string;
  as_of: string;
  total_return_pct: ValueObject;
  fee_drag_pct: ValueObject;
  reconciliation_diff_pct: ValueObject;
  contributions: HoldingContributionItem[];
  move_vs_market: MarketMoveSplitItem[];
  benchmark_decomposition: BenchmarkDecomposition;
  baselines: BaselineComparison;
  warnings: string[];
  citations: Record<string, string>;
}

const BASE_URL = '/v1';

async function request<T>(endpoint: string, options: RequestInit = {}, sessionHeader?: string): Promise<T> {
  const headers = new Headers(options.headers || {});
  headers.set('Accept', 'application/json');
  if (options.body && !(options.body instanceof FormData)) {
    headers.set('Content-Type', 'application/json');
  }
  const activeSession = sessionHeader || (typeof window !== 'undefined' ? localStorage.getItem('regintel_portfolio_session_id') : null) || 'user-default-session';
  headers.set('X-Session-ID', activeSession);

  const res = await fetch(`${BASE_URL}${endpoint}`, {
    ...options,
    headers,
  });

  const body: ResponseEnvelope<T> = await res.json().catch(() => ({
    status: 'error',
    data: null,
    error: { code: 'HTTP_ERROR', message: `HTTP ${res.status}: ${res.statusText}` },
  }));

  if (!res.ok || (body && typeof body === 'object' && 'status' in body && body.status === 'error')) {
    const errorMsg = (body as any)?.error?.message || `HTTP ${res.status}: ${res.statusText}`;
    throw new Error(errorMsg);
  }

  if (body && typeof body === 'object' && 'data' in body && (body as any).data !== undefined) {
    return (body as any).data as T;
  }

  return body as unknown as T;
}

// --- M4.10 Optional Extras Types ---

export interface PracticeGoalItem {
  id: string;
  title: string;
  category: string;
  description: string;
  target_description: string;
  current_value_display: string;
  status: 'MET' | 'NOT_MET' | 'IN_PROGRESS';
  explanation: string;
}

export interface PracticeGoalsResponse {
  portfolio_id: string;
  as_of_date: string;
  mode: string;
  goals: PracticeGoalItem[];
  disclaimer: string;
}

export interface HindsightHoldingImpact {
  symbol: string;
  weight_pct: number;
  return_pct: number | null;
  data_available: boolean;
  note?: string | null;
}

export interface HindsightScenarioResult {
  scenario_id: string;
  name: string;
  period_start: string;
  period_end: string;
  description: string;
  market_return_pct: number;
  portfolio_return_pct: number | null;
  difference_pct: number | null;
  data_completeness: 'FULL_DATA' | 'INSUFFICIENT_DATA';
  missing_symbols: string[];
  holdings_impact: HindsightHoldingImpact[];
  reading: string;
}

export interface HindsightStressResponse {
  portfolio_id: string;
  as_of_date: string;
  disclaimer: string;
  scenarios: HindsightScenarioResult[];
}

export interface TeacherExportResponse {
  portfolio_id: string;
  portfolio_name: string;
  generated_at: string;
  as_of_date: string;
  mode: string;
  html_content: string;
}

export const portfolioApi = {
  // Portfolios CRUD
  async listPortfolios(sessionId?: string): Promise<Portfolio[]> {
    return request<Portfolio[]>('/portfolios', { method: 'GET' }, sessionId);
  },

  async getPortfolio(portfolioId: string): Promise<Portfolio> {
    return request<Portfolio>(`/portfolios/${portfolioId}`, { method: 'GET' });
  },

  async createPortfolio(params: { owner_session_id?: string; starting_cash?: number; base_currency?: string }): Promise<Portfolio> {
    return request<Portfolio>('/portfolios', {
      method: 'POST',
      body: JSON.stringify(params),
    }, params.owner_session_id);
  },

  async deletePortfolio(portfolioId: string, sessionId?: string): Promise<{ deleted: boolean; portfolio_id: string }> {
    return request<{ deleted: boolean; portfolio_id: string }>(
      `/portfolios/${portfolioId}`,
      { method: 'DELETE' },
      sessionId
    );
  },

  // Quote & Preview
  async lookupQuote(symbol: string, asOfDate: string): Promise<{
    symbol: string;
    as_of_date: string;
    price: number | null;
    quote_id: string | null;
    quote_date: string | null;
    is_stale: boolean;
    is_valid: boolean;
    error_reason: string | null;
    warnings: string[];
    source: string;
  }> {
    return request(`/portfolios/quote/lookup?symbol=${encodeURIComponent(symbol)}&as_of_date=${encodeURIComponent(asOfDate)}`);
  },

  async previewOrder(portfolioId: string, order: {
    symbol: string;
    side: 'BUY' | 'SELL';
    quantity: number;
    as_of_date: string;
  }): Promise<OrderPreview> {
    return request<OrderPreview>(`/portfolios/${portfolioId}/orders/preview`, {
      method: 'POST',
      body: JSON.stringify(order),
    });
  },

  async submitOrder(portfolioId: string, order: {
    client_order_id: string;
    symbol: string;
    side: 'BUY' | 'SELL';
    quantity: number;
    as_of_date?: string;
    reasons?: string[];
    planned_holding_period?: string;
    private_note?: string;
  }): Promise<{
    order_id: string;
    portfolio_id: string;
    client_order_id: string;
    symbol: string;
    side: 'BUY' | 'SELL';
    quantity: number;
    execution_price: number | null;
    fee: number;
    status: 'FILLED' | 'REJECTED';
    reject_reason: string | null;
    cash_after: number;
    warnings: string[];
    decision_snapshot?: DecisionSnapshotItem;
  }> {
    return request(`/portfolios/${portfolioId}/orders`, {
      method: 'POST',
      body: JSON.stringify(order),
    });
  },

  async listOrders(portfolioId: string): Promise<OrderItem[]> {
    return request<OrderItem[]>(`/portfolios/${portfolioId}/orders`);
  },

  async getDecisions(portfolioId: string, sessionId?: string): Promise<DecisionSnapshotItem[]> {
    return request<DecisionSnapshotItem[]>(`/portfolios/${portfolioId}/decisions`, { method: 'GET' }, sessionId);
  },

  // Analytics & Behaviour
  async getAnalytics(portfolioId: string, asOfDate?: string): Promise<PortfolioAnalytics> {
    const q = asOfDate ? `?as_of_date=${encodeURIComponent(asOfDate)}` : '';
    return request<PortfolioAnalytics>(`/portfolios/${portfolioId}/analytics${q}`);
  },

  async getEquityCurve(portfolioId: string, asOfDate?: string): Promise<EquityCurvePoint[]> {
    const q = asOfDate ? `?as_of_date=${encodeURIComponent(asOfDate)}` : '';
    return request<EquityCurvePoint[]>(`/portfolios/${portfolioId}/equity-curve${q}`);
  },

  async getBehaviour(portfolioId: string, fromDate?: string, toDate?: string, sessionId?: string): Promise<BehaviourAnalytics> {
    const params = new URLSearchParams();
    if (fromDate) params.set('from', fromDate);
    if (toDate) params.set('to', toDate);
    const qs = params.toString() ? `?${params.toString()}` : '';
    return request<BehaviourAnalytics>(`/portfolios/${portfolioId}/behaviour${qs}`, { method: 'GET' }, sessionId);
  },

  // Return Attribution & Baselines (M4.8)
  async getAttribution(
    portfolioId: string,
    query?: { from?: string; to?: string; as_of?: string },
    sessionId?: string
  ): Promise<PortfolioAttribution> {
    const params = new URLSearchParams();
    if (query?.from) params.set('from', query.from);
    if (query?.to) params.set('to', query.to);
    if (query?.as_of) params.set('as_of', query.as_of);
    const qs = params.toString() ? `?${params.toString()}` : '';
    return request<PortfolioAttribution>(`/portfolios/${portfolioId}/attribution${qs}`, { method: 'GET' }, sessionId);
  },

  // AI Debriefs
  async generateDebrief(portfolioId: string, req: {
    tier?: string;
    from_date?: string;
    to_date?: string;
    view_mode?: 'SIMPLE' | 'DETAILED';
    include_private_notes?: boolean;
  }, sessionId?: string): Promise<SessionDebrief> {
    return request<SessionDebrief>(`/portfolios/${portfolioId}/debrief`, {
      method: 'POST',
      body: JSON.stringify(req),
    }, sessionId);
  },

  async listDebriefs(portfolioId: string, sessionId?: string): Promise<SessionDebriefSummary[]> {
    return request<SessionDebriefSummary[]>(`/portfolios/${portfolioId}/debriefs`, { method: 'GET' }, sessionId);
  },

  async deleteDebrief(portfolioId: string, debriefId: string, sessionId?: string): Promise<{ deleted: boolean; debrief_id: string }> {
    return request<{ deleted: boolean; debrief_id: string }>(
      `/portfolios/${portfolioId}/debriefs/${debriefId}`,
      { method: 'DELETE' },
      sessionId
    );
  },

  // Instrument search
  async searchInstruments(query: string): Promise<InstrumentItem[]> {
    // Practice trading uses the same 33-company demo set as Compare and Company Intelligence
    const res = await request<InstrumentItem[]>(`/instruments?query=${encodeURIComponent(query)}&limit=10&demo_set=true`);
    return res || [];
  },

  // Export download
  async downloadExport(portfolioId: string, format: 'pack' | 'ledger', sessionId?: string): Promise<void> {
    const headers = new Headers();
    if (sessionId) {
      headers.set('X-Session-ID', sessionId);
    }
    const res = await fetch(`${BASE_URL}/portfolios/${portfolioId}/export?format=${format}`, {
      headers,
    });
    if (!res.ok) {
      throw new Error(`Export download failed with status ${res.status}`);
    }
    const blob = await res.blob();
    const disposition = res.headers.get('Content-Disposition') || '';
    let filename = `portfolio_${portfolioId}_${format}.json`;
    const match = disposition.match(/filename="?([^"]+)"?/);
    if (match && match[1]) {
      filename = match[1];
    }
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    window.URL.revokeObjectURL(url);
    document.body.removeChild(a);
  },

  // M4.10 Optional Extras
  async getPracticeGoals(portfolioId: string, sessionId?: string): Promise<PracticeGoalsResponse> {
    return request<PracticeGoalsResponse>(`/portfolios/${portfolioId}/goals`, { method: 'GET' }, sessionId);
  },

  async getHindsightStress(portfolioId: string, sessionId?: string): Promise<HindsightStressResponse> {
    return request<HindsightStressResponse>(`/portfolios/${portfolioId}/stress-test`, { method: 'GET' }, sessionId);
  },

  async getTeacherReport(portfolioId: string, sessionId?: string): Promise<TeacherExportResponse> {
    return request<TeacherExportResponse>(`/portfolios/${portfolioId}/report`, { method: 'GET' }, sessionId);
  },

  async openTeacherReportHtml(portfolioId: string, sessionId?: string): Promise<void> {
    const headers = new Headers();
    if (sessionId) {
      headers.set('X-Session-ID', sessionId);
    }
    const res = await fetch(`${BASE_URL}/portfolios/${portfolioId}/report?format=html`, {
      headers,
    });
    if (!res.ok) {
      throw new Error(`Failed to load printable report: ${res.status}`);
    }
    const htmlText = await res.text();
    const printWindow = window.open('', '_blank');
    if (printWindow) {
      printWindow.document.write(htmlText);
      printWindow.document.close();
    }
  },
};
