import React, { useState, useEffect } from 'react';
import { Database, Server, Layers, AlertCircle, RefreshCw } from 'lucide-react';
import { ResponseEnvelope } from '../../api/client';

interface HealthData {
  status: string;
  services: {
    database: string;
    redis: string;
    neo4j: string;
  };
}

export const AdminHealthPage: React.FC = () => {
  const [healthEnvelope, setHealthEnvelope] = useState<ResponseEnvelope<HealthData> | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [fetchError, setFetchError] = useState<string | null>(null);

  const fetchHealth = async () => {
    setLoading(true);
    setFetchError(null);
    try {
      const res = await fetch('/v1/health');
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
            Foundation scaffold connectivity check verifying PostgreSQL, Redis, and Neo4j via shared response envelope.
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

        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          {/* Database */}
          <div className="p-3 rounded border border-border bg-surface flex items-center justify-between">
            <div className="flex items-center space-x-3">
              <Database className="w-4 h-4 text-text-muted" />
              <div>
                <div className="text-xs font-medium text-text">PostgreSQL</div>
                <div className="text-[13px] text-text-muted font-mono">pgvector</div>
              </div>
            </div>
            <span
              className={`text-[13px] font-mono uppercase px-1.5 py-0.5 rounded ${
                healthEnvelope?.data?.services.database === 'up'
                  ? 'bg-success-soft text-success'
                  : 'bg-danger-soft text-danger'
              }`}
            >
              {healthEnvelope?.data?.services.database || 'unknown'}
            </span>
          </div>

          {/* Redis */}
          <div className="p-3 rounded border border-border bg-surface flex items-center justify-between">
            <div className="flex items-center space-x-3">
              <Server className="w-4 h-4 text-text-muted" />
              <div>
                <div className="text-xs font-medium text-text">Redis</div>
                <div className="text-[13px] text-text-muted font-mono">Celery Broker</div>
              </div>
            </div>
            <span
              className={`text-[13px] font-mono uppercase px-1.5 py-0.5 rounded ${
                healthEnvelope?.data?.services.redis === 'up'
                  ? 'bg-success-soft text-success'
                  : 'bg-danger-soft text-danger'
              }`}
            >
              {healthEnvelope?.data?.services.redis || 'unknown'}
            </span>
          </div>

          {/* Neo4j */}
          <div className="p-3 rounded border border-border bg-surface flex items-center justify-between">
            <div className="flex items-center space-x-3">
              <Layers className="w-4 h-4 text-text-muted" />
              <div>
                <div className="text-xs font-medium text-text">Neo4j</div>
                <div className="text-[13px] text-text-muted font-mono">Knowledge Graph</div>
              </div>
            </div>
            <span
              className={`text-[13px] font-mono uppercase px-1.5 py-0.5 rounded ${
                healthEnvelope?.data?.services.neo4j === 'up'
                  ? 'bg-success-soft text-success'
                  : 'bg-danger-soft text-danger'
              }`}
            >
              {healthEnvelope?.data?.services.neo4j || 'unknown'}
            </span>
          </div>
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
