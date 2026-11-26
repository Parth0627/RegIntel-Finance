import { adminAuthHeaders } from './adminAuth';
/**
 * RegIntel Finance - Module 3 Curated Financial Terms API Client.
 * Connects to M3 glossary and context resolver endpoints.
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

export interface SourceRef {
  source_type: string;
  citation: string;
  evidence_id?: string | null;
  document_title?: string | null;
  page?: number | null;
  url?: string | null;
}

export interface GlossaryTermSummary {
  term_id: string;
  canonical_term: string;
  aliases: string[];
  category: string;
  difficulty: 'beginner' | 'intermediate' | 'advanced';
  definition_text: string;
  formula_id?: string | null;
  status: string;
  source_refs?: SourceRef[];
  readable_citations?: string[];
}

export interface GlossarySearchResponse {
  total: number;
  terms: GlossaryTermSummary[];
}

export interface WorkedExampleInput {
  name: string;
  value: number;
  unit: string;
  source_fact_id?: string | null;
  evidence_ids: string[];
  is_synthetic: boolean;
}

export interface WorkedExampleStep {
  step_number: number;
  title: string;
  description: string;
  expression: string;
  result: string;
}

export interface WorkedExample {
  is_synthetic: boolean;
  example_label: string;
  provenance_badge: string;
  inputs: Record<string, WorkedExampleInput>;
  steps: WorkedExampleStep[];
  result_value: number | null;
  result_unit: string;
  calculation_expression: string;
  interpretation: string;
}

export interface EvidenceChip {
  evidence_id: string;
  quote: string;
  page: number;
  section_path: string;
  version_id: string;
}

export interface DifficultyExplanation {
  level: string;
  title: string;
  summary: string;
  detail: string;
  key_takeaways: string[];
}

export interface ParaphraseSegment {
  text: string;
  evidence_ids: string[];
  term_id?: string | null;
}

export interface ParaphrasedExplanation {
  level: string;
  segments: ParaphraseSegment[];
  formula_expression: string;
  source: string;
  is_verified: boolean;
  rejection_reason?: string | null;
}

export interface ChatBlock {
  type: 'text' | 'formula' | 'example' | 'clarification' | 'related';
  text: string;
  value_ids?: string[];
  term_ids?: string[];
  formula_expression?: string;
}

export interface TrendPoint {
  period: string;
  value: number;
  label: string;
}

export interface ExampleOption {
  option_id: string;
  instrument_id?: string | null;
  display_name: string;
  data_source_label: string;
  is_synthetic: boolean;
  provenance_badge: string;
}

export interface ExampleCard {
  example_label: string;
  provenance_badge: string;
  inputs: Record<string, {
    value: number | string | null;
    unit?: string | null;
    provenance_class?: string | null;
    evidence_ids?: string[];
    period?: string | null;
    is_synthetic?: boolean;
  }>;
  formula_steps?: string[];
  calculation_steps?: any[];
  result_value?: number | null;
  result_unit?: string;
  reading_sentences?: string[];
  trend?: TrendPoint[];
  historical_trend?: TrendPoint[];
  peer_context?: {
    peer_name: string;
    peer_value: number;
    difference_note: string;
  } | null;
  is_synthetic: boolean;
  statutory_caveat?: string;
}

export interface ChatResponse {
  session_id: string;
  message_id: string;
  mode: 'GROUNDED' | 'GENERAL' | 'CLARIFICATION' | 'REDIRECT';
  intent: string;
  blocks: ChatBlock[];
  plain_text: string;
  follow_ups: string[];
  language: string;
  source_path: string;
  model_id: string;
  example_card?: ExampleCard | null;
  example_options?: ExampleOption[];
  pii_masked: boolean;
  warnings: string[];
}

export interface ChatSessionResponse {
  id: string;
  user_id: string;
  title: string;
  created_at: string;
  updated_at: string;
  message_count: number;
}

export interface ChatMessageItem {
  id: string;
  role: 'user' | 'assistant';
  content_json: {
    text?: string;
    blocks?: ChatBlock[];
  };
  mode?: string | null;
  model_id?: string | null;
  source_path?: string | null;
  created_at: string;
}

export interface ChatSessionDetail {
  id: string;
  user_id: string;
  title: string;
  created_at: string;
  updated_at: string;
  messages: ChatMessageItem[];
}

export interface UnknownTermItem {
  id: string;
  term_text: string;
  count: number;
  first_seen_at: string;
  last_seen_at: string;
  status: 'PENDING' | 'DRAFTED' | 'REJECTED';
  reviewed_by?: string | null;
  reviewed_at?: string | null;
  notes?: string | null;
}

export interface ChatFeedbackItem {
  message_id: string;
  session_id: string;
  role: string;
  mode: string;
  source_path?: string | null;
  model_id?: string | null;
  plain_text: string;
  helpful: boolean;
  comment?: string | null;
  timestamp: string;
}

export interface ChatUsageResponse {
  total_sessions: number;
  total_messages: number;
  source_distribution: Record<string, number>;
  cache_entries: number;
  estimated_cache_hit_rate_pct: number;
  caps: {
    groq_daily_request_cap: number;
    groq_daily_token_cap: number;
    chat_per_user_per_hour: number;
    llm_primary: string;
    llm_fallback: string;
  };
}

export interface GlossaryTermDetail {
  term_id: string;
  canonical_term: string;
  aliases: string[];
  category: string;
  difficulty: 'beginner' | 'intermediate' | 'advanced';
  definition_text: string;
  plain_meaning?: string | null;
  why_it_matters?: string | null;
  how_to_read?: string | null;
  limitations?: string | null;
  simple_analogy?: string | null;
  common_misconceptions?: string[];
  related_term_ids?: string[];
  status: string;
  readable_citations?: string[];
}

export interface TermExplainResponse {
  status: string;
  needs_clarification: boolean;
  clarification_message?: string | null;
  suggestions?: any[];
  term?: GlossaryTermSummary | null;
  formula?: {
    formula_id: string;
    name: string;
    expression: string;
    latex_expression: string;
    inputs: string[];
    unit: string;
    description: string;
  } | null;
  context?: {
    company_id?: string | null;
    company_name?: string | null;
    period?: string | null;
    basis?: string | null;
    clicked_value?: number | null;
    fact_ids: string[];
  } | null;
  worked_example?: WorkedExample | null;
  provenance_badge?: string;
  difficulty_explanation?: DifficultyExplanation | null;
  paraphrased_explanation?: ParaphrasedExplanation | null;
  evidence_chips: EvidenceChip[];
  warnings: string[];
}

class LearningApiClient {
  private baseUrl: string;

  constructor(baseUrl: string = '/v1') {
    this.baseUrl = baseUrl.replace(/\/+$/, '');
  }

  private async request<T>(endpoint: string, options: RequestInit = {}): Promise<ResponseEnvelope<T>> {
    const res = await fetch(`${this.baseUrl}${endpoint}`, {
      ...options,
      headers: {
        'Content-Type': 'application/json',
        ...options.headers,
      },
    });

    if (!res.ok) {
      const errBody = await res.json().catch(() => null);
      throw new Error(errBody?.error?.message || `HTTP ${res.status}: ${res.statusText}`);
    }

    return res.json();
  }

  async searchGlossary(q?: string, category?: string, difficulty?: string): Promise<ResponseEnvelope<GlossarySearchResponse>> {
    const params = new URLSearchParams();
    if (q) params.set('query', q);
    if (category && category !== 'all') params.set('category', category);
    if (difficulty && difficulty !== 'all') params.set('difficulty', difficulty);
    return this.request<GlossarySearchResponse>(`/glossary?${params.toString()}`);
  }

  async explainTerm(req: {
    term_id: string;
    metric_id?: string;
    company_id?: string;
    period?: string;
    basis?: string;
    learner_level?: string;
    enable_llm_paraphrase?: boolean;
  }): Promise<ResponseEnvelope<TermExplainResponse>> {
    return this.request<TermExplainResponse>('/terms/explain', {
      method: 'POST',
      body: JSON.stringify(req),
    });
  }

  async chat(req: {
    message: string;
    session_id?: string;
    user_id?: string;
    level?: 'beginner' | 'intermediate';
    context?: {
      term_id?: string;
      company_id?: string;
      period?: string;
      fact_id?: string;
    };
  }): Promise<ResponseEnvelope<ChatResponse>> {
    return this.request<ChatResponse>('/terms/chat', {
      method: 'POST',
      body: JSON.stringify(req),
    });
  }

  async listSessions(userId: string = 'anonymous_learner'): Promise<ResponseEnvelope<ChatSessionResponse[]>> {
    return this.request<ChatSessionResponse[]>(`/terms/chat/sessions?user_id=${encodeURIComponent(userId)}`);
  }

  async getSession(sessionId: string, userId?: string): Promise<ResponseEnvelope<ChatSessionDetail>> {
    const url = userId
      ? `/terms/chat/sessions/${encodeURIComponent(sessionId)}?user_id=${encodeURIComponent(userId)}`
      : `/terms/chat/sessions/${encodeURIComponent(sessionId)}`;
    return this.request<ChatSessionDetail>(url);
  }

  async deleteSession(sessionId: string, userId?: string): Promise<ResponseEnvelope<{ deleted: boolean; session_id: string }>> {
    const url = userId
      ? `/terms/chat/sessions/${encodeURIComponent(sessionId)}?user_id=${encodeURIComponent(userId)}`
      : `/terms/chat/sessions/${encodeURIComponent(sessionId)}`;
    return this.request<{ deleted: boolean; session_id: string }>(url, {
      method: 'DELETE',
    });
  }

  async deleteAllSessions(userId: string = 'anonymous_learner'): Promise<ResponseEnvelope<{ deleted_count: number }>> {
    return this.request<{ deleted_count: number }>(`/terms/chat/sessions?user_id=${encodeURIComponent(userId)}`, {
      method: 'DELETE',
    });
  }

  async getTermDetail(termId: string): Promise<ResponseEnvelope<GlossaryTermDetail>> {
    return this.request<GlossaryTermDetail>(`/terms/${encodeURIComponent(termId)}`);
  }

  async renameSession(
    sessionId: string,
    title: string,
    userId?: string
  ): Promise<ResponseEnvelope<{ renamed: boolean; session_id: string; title: string }>> {
    const url = userId
      ? `/terms/chat/sessions/${encodeURIComponent(sessionId)}?user_id=${encodeURIComponent(userId)}`
      : `/terms/chat/sessions/${encodeURIComponent(sessionId)}`;
    return this.request<{ renamed: boolean; session_id: string; title: string }>(url, {
      method: 'PATCH',
      body: JSON.stringify({ title }),
    });
  }

  async submitFeedback(
    messageId: string,
    helpful: boolean,
    comment?: string
  ): Promise<ResponseEnvelope<{ recorded: boolean; message_id: string; helpful: boolean }>> {
    return this.request<{ recorded: boolean; message_id: string; helpful: boolean }>(
      `/terms/chat/messages/${encodeURIComponent(messageId)}/feedback`,
      {
        method: 'POST',
        body: JSON.stringify({ helpful, comment }),
      }
    );
  }

  async listFeedback(limit: number = 50): Promise<ResponseEnvelope<ChatFeedbackItem[]>> {
    return this.request<ChatFeedbackItem[]>(`/admin/terms/feedback?limit=${limit}`, { headers: adminAuthHeaders() });
  }

  async getUsage(): Promise<ResponseEnvelope<ChatUsageResponse>> {
    return this.request<ChatUsageResponse>('/admin/terms/usage', { headers: adminAuthHeaders() });
  }

  async listApprovedTerms(query?: string, category?: string): Promise<ResponseEnvelope<GlossaryTermDetail[]>> {
    const params = new URLSearchParams();
    if (query) params.set('q', query);
    if (category && category !== 'ALL') params.set('category', category);
    params.set('limit', '100');
    // The endpoint returns search results ({ term, matched_alias, relevance_score }); callers want the terms
    const res = await this.request<Array<GlossaryTermDetail | { term: GlossaryTermDetail }>>(`/terms?${params.toString()}`);
    const rank = { beginner: 0, intermediate: 1, advanced: 2 } as Record<string, number>;
    const terms = (res.data || [])
      .map((item) => ('term' in item && item.term ? item.term : (item as GlossaryTermDetail)))
      .filter((t) => t && t.canonical_term)
      .sort((x, y) => (rank[x.difficulty] ?? 3) - (rank[y.difficulty] ?? 3) || x.canonical_term.localeCompare(y.canonical_term));
    return { ...res, data: terms } as ResponseEnvelope<GlossaryTermDetail[]>;
  }

  async getExampleOptions(termId: string): Promise<ResponseEnvelope<ExampleOption[]>> {
    return this.request<ExampleOption[]>(`/terms/${encodeURIComponent(termId)}/example-options`);
  }

  async calculateExample(
    termId: string,
    optionId?: string,
    companyId?: string
  ): Promise<ResponseEnvelope<ExampleCard>> {
    return this.request<ExampleCard>('/terms/example', {
      method: 'POST',
      body: JSON.stringify({
        term_id: termId,
        option_id: optionId,
        company_id: companyId,
      }),
    });
  }

  async listUnknownTerms(status?: string, limit: number = 50): Promise<ResponseEnvelope<UnknownTermItem[]>> {
    const params = new URLSearchParams();
    if (status && status !== 'ALL') params.set('status', status);
    params.set('limit', limit.toString());
    return this.request<UnknownTermItem[]>(`/admin/glossary/unknown-terms?${params.toString()}`, { headers: adminAuthHeaders() });
  }

  async draftUnknownTerm(unknownTermId: string, reviewerId: string = 'admin', note?: string): Promise<ResponseEnvelope<any>> {
    const params = new URLSearchParams();
    params.set('reviewer_id', reviewerId);
    if (note) params.set('note', note);
    return this.request<any>(`/admin/glossary/unknown-terms/${encodeURIComponent(unknownTermId)}/draft?${params.toString()}`, {
      method: 'POST',
      headers: adminAuthHeaders(),
    });
  }
}

export const learningApi = new LearningApiClient();
