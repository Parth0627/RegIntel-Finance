import React, { useState, useEffect } from 'react';
import {
  Activity,
  Cpu,
  RefreshCw,
  Zap,
} from 'lucide-react';
import { learningApi, ChatUsageResponse } from '../../api/learningApi';

export const TermsUsageAdminPage: React.FC = () => {
  const [usage, setUsage] = useState<ChatUsageResponse | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const fetchUsage = async () => {
    setIsLoading(true);
    setError(null);
    try {
      const res = await learningApi.getUsage();
      if (res.data) {
        setUsage(res.data);
      }
    } catch (err: any) {
      setError(err?.message || 'Failed to load telemetry metrics');
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    fetchUsage();
  }, []);

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-4 border-b border-border">
        <div>
          <h1 className="text-xl font-bold text-text tracking-tight flex items-center space-x-2">
            <Activity className="w-5 h-5 text-primary" />
            <span>Chatbot Telemetry & Rate Caps</span>
          </h1>
          <p className="text-xs text-text-muted mt-1">
            Monitor API request throughput, in-memory cache hit rates, multi-tier provider fallbacks, and daily regulatory quotas.
          </p>
        </div>

        <button
          onClick={fetchUsage}
          disabled={isLoading}
          className="px-3 py-1.5 rounded bg-surface border border-border hover:bg-surface-raised text-text text-xs font-medium transition-colors flex items-center space-x-1.5 self-start sm:self-auto"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${isLoading ? 'animate-spin' : ''}`} />
          <span>Refresh Metrics</span>
        </button>
      </div>

      {/* Error Banner */}
      {error && (
        <div className="p-3 rounded-lg bg-danger-soft border border-danger/20 text-danger text-xs">
          {error}
        </div>
      )}

      {/* Primary KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-4 gap-4">
        <div className="p-4 rounded-lg bg-surface border border-border space-y-1">
          <span className="text-[13px] font-mono uppercase text-text-muted">Total Conversations</span>
          <div className="text-2xl font-bold font-mono text-text">
            {usage?.total_sessions ?? '—'}
          </div>
          <span className="text-[13px] text-text-subtle">Aggregated learner threads</span>
        </div>

        <div className="p-4 rounded-lg bg-surface border border-border space-y-1">
          <span className="text-[13px] font-mono uppercase text-text-muted">Total Messages Exchanged</span>
          <div className="text-2xl font-bold font-mono text-text">
            {usage?.total_messages ?? '—'}
          </div>
          <span className="text-[13px] text-text-subtle">User prompts and assistant answers</span>
        </div>

        <div className="p-4 rounded-lg bg-surface border border-border space-y-1">
          <span className="text-[13px] font-mono uppercase text-success">Cache Hit Rate</span>
          <div className="text-2xl font-bold font-mono text-success">
            {usage?.estimated_cache_hit_rate_pct ?? 0}%
          </div>
          <span className="text-[13px] text-text-subtle">
            {usage?.cache_entries ?? 0} hot in-memory cached responses
          </span>
        </div>

        <div className="p-4 rounded-lg bg-surface border border-border space-y-1">
          <span className="text-[13px] font-mono uppercase text-primary">Hourly User Budget</span>
          <div className="text-2xl font-bold font-mono text-primary">
            {usage?.caps.chat_per_user_per_hour ?? 60}
          </div>
          <span className="text-[13px] text-text-subtle">Queries allowed per user / hour</span>
        </div>
      </div>

      {/* Source Path Fallback Distribution & Daily Caps */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        {/* Fallback Distribution */}
        <div className="p-5 rounded-lg bg-surface border border-border space-y-4">
          <div className="flex items-center space-x-2 border-b border-border pb-3">
            <Cpu className="w-4 h-4 text-primary" />
            <h3 className="text-xs font-semibold text-text uppercase tracking-wider font-mono">
              Provider Execution Distribution
            </h3>
          </div>

          <div className="space-y-3">
            <div>
              <div className="flex items-center justify-between text-xs mb-1">
                <span className="font-semibold text-text">Primary LLM (Groq Cloud)</span>
                <span className="font-mono text-text-muted">
                  {usage?.source_distribution?.groq ?? 0} responses
                </span>
              </div>
              <div className="w-full bg-surface-raised rounded-full h-2">
                <div
                  className="bg-primary h-2 rounded-full transition-all duration-300"
                  style={{
                    width: `${
                      usage && usage.total_messages > 0
                        ? Math.min(100, Math.round(((usage.source_distribution.groq || 0) / usage.total_messages) * 100))
                        : 0
                    }%`,
                  }}
                />
              </div>
            </div>

            <div>
              <div className="flex items-center justify-between text-xs mb-1">
                <span className="font-semibold text-text">Fallback LLM (Google Gemini)</span>
                <span className="font-mono text-text-muted">
                  {usage?.source_distribution?.gemini ?? 0} responses
                </span>
              </div>
              <div className="w-full bg-surface-raised rounded-full h-2">
                <div
                  className="bg-warning h-2 rounded-full transition-all duration-300"
                  style={{
                    width: `${
                      usage && usage.total_messages > 0
                        ? Math.min(100, Math.round(((usage.source_distribution.gemini || 0) / usage.total_messages) * 100))
                        : 0
                    }%`,
                  }}
                />
              </div>
            </div>

            <div>
              <div className="flex items-center justify-between text-xs mb-1">
                <span className="font-semibold text-text">Deterministic Template Engine</span>
                <span className="font-mono text-text-muted">
                  {usage?.source_distribution?.template ?? 0} responses
                </span>
              </div>
              <div className="w-full bg-surface-raised rounded-full h-2">
                <div
                  className="bg-success h-2 rounded-full transition-all duration-300"
                  style={{
                    width: `${
                      usage && usage.total_messages > 0
                        ? Math.min(100, Math.round(((usage.source_distribution.template || 0) / usage.total_messages) * 100))
                        : 0
                    }%`,
                  }}
                />
              </div>
            </div>
          </div>
        </div>

        {/* Daily Configured Caps */}
        <div className="p-5 rounded-lg bg-surface border border-border space-y-4">
          <div className="flex items-center space-x-2 border-b border-border pb-3">
            <Zap className="w-4 h-4 text-warning" />
            <h3 className="text-xs font-semibold text-text uppercase tracking-wider font-mono">
              Configured Safety Caps & Quotas
            </h3>
          </div>

          <div className="divide-y divide-border text-xs">
            <div className="py-2.5 flex items-center justify-between">
              <span className="text-text">Groq Daily Request Cap</span>
              <span className="font-mono font-semibold text-text">
                {usage?.caps.groq_daily_request_cap?.toLocaleString() ?? 500} req / day
              </span>
            </div>
            <div className="py-2.5 flex items-center justify-between">
              <span className="text-text">Groq Daily Token Budget</span>
              <span className="font-mono font-semibold text-text">
                {usage?.caps.groq_daily_token_cap?.toLocaleString() ?? 250000} tokens / day
              </span>
            </div>
            <div className="py-2.5 flex items-center justify-between">
              <span className="text-text">Chat Per User Per Hour</span>
              <span className="font-mono font-semibold text-text">
                {usage?.caps.chat_per_user_per_hour ?? 60} req / hr
              </span>
            </div>
            <div className="py-2.5 flex items-center justify-between">
              <span className="text-text">Configured Primary Engine</span>
              <span className="font-mono px-2 py-0.5 rounded bg-primary-soft text-primary font-semibold uppercase text-[13px]">
                {usage?.caps.llm_primary || 'groq'}
              </span>
            </div>
            <div className="py-2.5 flex items-center justify-between">
              <span className="text-text">Configured Fallback Engine</span>
              <span className="font-mono px-2 py-0.5 rounded bg-surface-raised border border-border text-text-muted font-semibold uppercase text-[13px]">
                {usage?.caps.llm_fallback || 'gemini'}
              </span>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
