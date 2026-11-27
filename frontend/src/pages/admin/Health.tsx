import React, { useState, useEffect } from 'react';
import { Database, Share2, LineChart, Sparkles, AlertCircle, RefreshCw } from 'lucide-react';
import { ResponseEnvelope } from '../../api/client';
import { authFetch } from '../../api/http';

interface HealthData {
  status: string;
  services: { database?: string; graph?: string; prices?: string; llm?: string };
  details?: {
    database?: { engine?: string };
    graph?: { store?: string; nodes?: number; edges?: number };
    prices?: { latest_close?: string | null; age_days?: number | null };
    llm?: { providers?: string[]; fallback?: string };
  };
}

/** "up" and "on" are good; "off" is a valid choice (informational); anything else needs attention. */
const badgeClass = (state?: string) =>
  state === 'up' || state === 'on'
    ? 'bg-success-soft text-success'
    : state === 'off'
    ? 'bg-surface-raised text-text-muted border border-border'
    : state === 'stale'
    ? 'bg-warning-soft text-warning'
    : 'bg-danger-soft text-danger';

export const AdminHealthPage: React.FC = () => {
  const [healthEnvelope, setHealthEnvelope] = useState<ResponseEnvelope<HealthData> | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [fetchError, setFetchError] = useState<string | null>(null);

  const fetchHealth = async () => {
    setLoading(true);
    setFetchError(null);
    try {
      const res = await authFetch('/v1/health');
      const json: ResponseEnvelope<HealthData> = await res.json();
      setHealthEnvelope(json);
    } catch (err) {
      setFetchError(err instanceof Error ? err.message : 'Unknown connection error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchHealth();
  }, []);

  return (
    <div className="w-full max-w-content mx-auto px-gutter py-4 space-y-4">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-text">System Infrastructure Status</h1>
          <p className="text-xs text-text-muted mt-1">
            What this deployment runs on: the SQLite database, the in-memory company graph, stored prices and LLM calls.
          </p>
        </div>

        <button
          onClick={fetchHealth}
          disabled={loading}
          className="px-3 py-1.5 rounded border border-border bg-surface-raised hover:bg-surface text-xs font-medium text-text flex items-center space-x-1.5 transition-colors shadow-2xs"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
          <span>Refresh Health</span>
        </button>
      </div>

      {fetchError && (
        <div className="p-4 rounded border border-danger/30 bg-danger-soft text-danger text-xs flex items-center space-x-2">
          <AlertCircle className="w-4 h-4 shrink-0" />
          <span>API Connection Error: {fetchError}. Ensure FastAPI backend is listening.</span>
        </div>
      )}

      {/* Service Status Grid */}
      <div className="rounded border border-border bg-surface-raised p-5 shadow-2xs space-y-4">
        <div className="flex items-center justify-between">
          <span className="text-xs font-semibold uppercase tracking-wider text-text-muted">
            Overall Service Status
          </span>
          {loading ? (
            <span className="text-xs text-text-muted animate-pulse">Checking connectivity...</span>
          ) : (
            <span
              className={`text-xs font-mono uppercase px-2 py-0.5 rounded font-medium border ${
                healthEnvelope?.status === 'ok'
                  ? 'bg-success-soft text-success border-success/30'
                  : 'bg-warning-soft text-warning border-warning/30'
              }`}
            >
              {healthEnvelope?.status === 'ok' ? 'Healthy' : 'Partial'}
            </span>
          )}
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-3" data-testid="health-services">
          {(() => {
            const sv = healthEnvelope?.data?.services || {};
            const dt = healthEnvelope?.data?.details || {};
            const cards = [
              {
                key: 'database',
                icon: <Database className="w-4 h-4 text-text-muted" />,
                title: 'Database',
                sub: dt.database?.engine === 'sqlite' ? 'SQLite (data/regintel.db)' : dt.database?.engine || 'Not reported',
              },
              {
                key: 'graph',
                icon: <Share2 className="w-4 h-4 text-text-muted" />,
                title: 'Company graph',
                sub: dt.graph ? `${dt.graph.nodes ?? 0} nodes, ${dt.graph.edges ?? 0} edges (in memory)` : 'Not reported',
              },
              {
                key: 'prices',
                icon: <LineChart className="w-4 h-4 text-text-muted" />,
                title: 'Prices',
                sub: dt.prices?.latest_close
                  ? `Newest close ${dt.prices.latest_close} (${dt.prices.age_days} days ago)`
                  : 'No stored prices',
              },
              {
                key: 'llm',
                icon: <Sparkles className="w-4 h-4 text-text-muted" />,
                title: 'LLM calls',
                sub:
                  sv.llm === 'on'
                    ? `On: ${(dt.llm?.providers || []).join(', ')}`
                    : 'Off: template summaries and glossary answers',
              },
            ];
            return cards.map((c) => {
              const state = (sv as Record<string, string | undefined>)[c.key];
              return (
                <div
                  key={c.key}
                  data-testid={`health-${c.key}`}
                  className="p-3 rounded border border-border bg-surface flex items-center justify-between gap-3"
                >
                  <div className="flex items-center space-x-3 min-w-0">
                    {c.icon}
                    <div className="min-w-0">
                      <div className="text-sm font-medium text-text">{c.title}</div>
                      <div className="text-[13px] text-text-muted truncate" title={c.sub}>{c.sub}</div>
                    </div>
                  </div>
                  <span className={`text-[13px] font-mono uppercase px-1.5 py-0.5 rounded shrink-0 ${badgeClass(state)}`}>
                    {state || 'unknown'}
                  </span>
                </div>
              );
            });
          })()}
        </div>
      </div>

      {/* Shared Envelope Provenance */}
      {healthEnvelope && (
        <div className="rounded border border-border bg-surface-raised p-5 shadow-2xs">
          <span className="text-xs font-semibold uppercase tracking-wider text-text-muted block mb-3">
            Shared Envelope Provenance
          </span>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4 text-xs">
            <div>
              <span className="text-[13px] text-text-muted block">Schema Version</span>
              <span className="font-mono font-medium text-text">{healthEnvelope.schema_version}</span>
            </div>
            <div>
              <span className="text-[13px] text-text-muted block">Corpus Version</span>
              <span className="font-mono font-medium text-text">{healthEnvelope.corpus_version}</span>
            </div>
            <div>
              <span className="text-[13px] text-text-muted block">Request ID</span>
              <span className="font-mono font-medium text-text truncate block" title={healthEnvelope.request_id}>
                {healthEnvelope.request_id}
              </span>
            </div>
            <div>
              <span className="text-[13px] text-text-muted block">As Of (UTC)</span>
              <span className="font-mono font-medium text-text">
                {new Date(healthEnvelope.as_of).toLocaleTimeString()}
              </span>
            </div>
          </div>

          {healthEnvelope.warnings.length > 0 && (
            <div className="mt-4 p-3 rounded bg-warning-soft border border-warning/30 text-text text-xs space-y-1">
              <span className="font-semibold text-warning block">Warnings</span>
              {healthEnvelope.warnings.map((w: any, idx: number) => (
                <div key={idx} className="font-mono text-[13px] text-text-muted">
                  [{typeof w === 'string' ? 'WARN' : w.code}]: {typeof w === 'string' ? w : w.message}
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
};
