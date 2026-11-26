import React, { useCallback, useEffect, useState } from 'react';
import { Database, Play, RefreshCw, AlertTriangle } from 'lucide-react';
import { apiClient, MarketDataStatus, ProviderRunRecord } from '../../api/client';
import { ADMIN_TOKEN } from '../../api/adminAuth';

/**
 * Admin: market data sources. Shows provider health, recent refresh runs and a
 * "Run refresh now" button (POST /v1/admin/market/refresh, admin token required).
 */

const STATE_DOT: Record<string, string> = {
  green: 'bg-success',
  amber: 'bg-warning',
  grey: 'bg-text-subtle',
};

export const AdminDataSourcesPage: React.FC = () => {
  const [adminToken, setAdminToken] = useState(ADMIN_TOKEN);
  const [status, setStatus] = useState<MarketDataStatus | null>(null);
  const [runs, setRuns] = useState<ProviderRunRecord[] | null>(null);
  const [running, setRunning] = useState(false);
  const [symbols, setSymbols] = useState('');
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadPublicStatus = useCallback(async () => {
    try {
      const res = await apiClient.getMarketDataStatus();
      if (res.data) setStatus(res.data);
    } catch (err: any) {
      setError(err?.message || 'Failed to load market data status');
    }
  }, []);

  const loadRuns = useCallback(async () => {
    if (!adminToken.trim()) return;
    try {
      const res = await apiClient.getAdminMarketRuns(adminToken.trim());
      if (res.data) {
        setStatus(res.data.status);
        setRuns(res.data.runs);
        setRunning(res.data.refresh_running);
        setError(null);
      }
    } catch (err: any) {
      setError(err?.message || 'Failed to load provider runs (check the admin token)');
    }
  }, [adminToken]);

  useEffect(() => {
    loadPublicStatus();
  }, [loadPublicStatus]);

  // Poll while a refresh is running
  useEffect(() => {
    if (!running) return;
    const t = setInterval(loadRuns, 4000);
    return () => clearInterval(t);
  }, [running, loadRuns]);

  const runRefresh = async () => {
    setMessage(null);
    setError(null);
    const list = symbols
      .split(/[\s,]+/)
      .map((s) => s.trim().toUpperCase())
      .filter(Boolean);
    try {
      const res = await apiClient.startAdminMarketRefresh(adminToken.trim(), list);
      const st = res.data?.status;
      setMessage(st === 'already_running' ? 'A refresh is already running.' : 'Refresh started. Results appear below when it finishes.');
      setRunning(true);
      loadRuns();
    } catch (err: any) {
      setError(err?.message || 'Failed to start refresh (check the admin token)');
    }
  };

  return (
    <div className="w-full max-w-content mx-auto px-gutter py-4 space-y-4">
      <div className="flex items-center space-x-2">
        <Database className="w-5 h-5 text-primary" />
        <h1 className="text-lg font-semibold text-text">Market Data Sources</h1>
      </div>

      {status && (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
          <div className="rounded border border-border bg-surface p-3">
            <div className="text-text-muted">Prices as of</div>
            <div className="text-base font-mono font-semibold text-text" data-testid="admin-prices-as-of">
              {status.prices_as_of ?? 'no data'}
            </div>
            <div className="text-text-subtle">Last completed trading day: {status.last_completed_trading_day}</div>
          </div>
          <div className="rounded border border-border bg-surface p-3">
            <div className="text-text-muted">Freshness</div>
            <div className={`text-base font-semibold ${status.is_stale ? 'text-warning' : 'text-text'}`}>
              {status.is_stale ? `${status.trading_days_behind} trading day(s) behind` : 'Up to date'}
            </div>
            <div className="text-text-subtle">
              Scheduler {status.scheduler_enabled ? 'enabled (daily after 16:45 IST)' : 'disabled (PRICE_REFRESH_ENABLED is off)'}
            </div>
          </div>
          <div className="rounded border border-border bg-surface p-3">
            <div className="text-text-muted">Holiday calendar</div>
            <div className="text-base font-semibold text-text">
              {status.holiday_calendar_loaded ? 'Loaded' : 'Not loaded'}
            </div>
            <div className="text-text-subtle">data/calendar/nse_holidays.yaml</div>
          </div>
        </div>
      )}

      {status && (
        <div className="rounded border border-border bg-surface divide-y divide-border text-xs">
          {status.providers.map((p) => (
            <div key={p.name} className="p-3 flex flex-wrap items-center gap-3" data-testid={`admin-provider-${p.name}`}>
              <span className={`w-2 h-2 rounded-full ${STATE_DOT[p.state]}`} />
              <span className="font-semibold text-text">{p.label}</span>
              <span className="text-text-subtle uppercase text-[13px]">{p.role}</span>
              <span className="text-text-muted">{p.reason}</span>
              <span className="ml-auto text-text-subtle font-mono">
                {p.last_success_at ? `last success ${new Date(p.last_success_at).toLocaleString('en-IN')}` : 'no successful run'}
              </span>
            </div>
          ))}
        </div>
      )}

      <div className="rounded border border-border bg-surface p-4 space-y-3 text-xs">
        <div className="flex flex-wrap items-end gap-3">
          <label className="flex flex-col space-y-1">
            <span className="text-text-muted">Admin token</span>
            <input
              type="password"
              autoComplete="off"
              value={adminToken}
              onChange={(e) => setAdminToken(e.target.value)}
              className="px-2 py-1.5 rounded border border-border bg-surface-raised text-text w-64"
              placeholder="Value of ADMIN_TOKEN"
            />
          </label>
          <label className="flex flex-col space-y-1">
            <span className="text-text-muted">Symbols (optional)</span>
            <input
              value={symbols}
              onChange={(e) => setSymbols(e.target.value)}
              className="px-2 py-1.5 rounded border border-border bg-surface-raised text-text w-64"
              placeholder="e.g. TCS INFY (blank = all)"
            />
          </label>
          <button
            type="button"
            onClick={loadRuns}
            disabled={!adminToken.trim()}
            className="px-3 py-1.5 rounded border border-border text-text hover:bg-surface-raised disabled:opacity-50 flex items-center space-x-1"
          >
            <RefreshCw className="w-3.5 h-3.5" />
            <span>Load runs</span>
          </button>
          <button
            type="button"
            onClick={runRefresh}
            disabled={!adminToken.trim() || running}
            className="px-3 py-1.5 rounded bg-primary text-primary-contrast font-semibold hover:bg-primary-hover disabled:opacity-50 flex items-center space-x-1"
          >
            <Play className="w-3.5 h-3.5" />
            <span>{running ? 'Refresh running…' : 'Run refresh now'}</span>
          </button>
        </div>
        {message && <div className="text-text">{message}</div>}
        {error && (
          <div className="text-danger flex items-center space-x-1">
            <AlertTriangle className="w-3.5 h-3.5" />
            <span>{error}</span>
          </div>
        )}
      </div>

      {runs && (
        <table className="w-full text-xs border border-border bg-surface">
          <thead className="bg-surface-raised text-text-muted">
            <tr>
              <th className="text-left p-2">Provider</th>
              <th className="text-left p-2">Started</th>
              <th className="text-right p-2">Duration</th>
              <th className="text-right p-2">Rows added</th>
              <th className="text-left p-2">Outcome</th>
            </tr>
          </thead>
          <tbody>
            {runs.length === 0 && (
              <tr>
                <td colSpan={5} className="p-3 text-text-subtle">No refresh runs recorded yet.</td>
              </tr>
            )}
            {runs.map((r) => (
              <tr key={r.run_id} className="border-t border-border">
                <td className="p-2 font-mono text-text">{r.provider}</td>
                <td className="p-2 text-text-muted">{r.started ? new Date(r.started).toLocaleString('en-IN') : '-'}</td>
                <td className="p-2 text-right font-mono">{r.duration_seconds ?? '-'}s</td>
                <td className="p-2 text-right font-mono">{r.rows}</td>
                <td className={`p-2 ${r.ok ? 'text-text' : 'text-danger'}`}>{r.ok ? 'OK' : `Failed: ${r.error ?? ''}`}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
};
