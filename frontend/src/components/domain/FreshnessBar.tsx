import React, { useEffect, useState } from 'react';
import { Clock, ShieldCheck, AlertTriangle } from 'lucide-react';
import { apiClient, DataProviderChip, MarketDataStatus } from '../../api/client';

/**
 * Market data status bar.
 * Everything shown comes from GET /v1/market/status: market open/closed from the NSE
 * calendar (IST), "Prices as of" = latest real end-of-day bar (synthetic demo bars ignored),
 * and provider chips coloured by their actual last refresh.
 */

const CHIP_DOT: Record<DataProviderChip['state'], string> = {
  green: 'bg-success',
  amber: 'bg-warning',
  grey: 'bg-text-subtle',
};

const formatDate = (iso: string | null | undefined): string => {
  if (!iso) return 'unknown';
  const d = new Date(`${iso}T00:00:00`);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' });
};

const chipTitle = (chip: DataProviderChip): string => {
  const parts = [`${chip.label} (${chip.role})`, chip.reason];
  if (chip.last_success_at) parts.push(`Last successful refresh: ${new Date(chip.last_success_at).toLocaleString('en-IN')}`);
  if (chip.last_run_at && chip.last_rows !== null) parts.push(`Last run added ${chip.last_rows} rows`);
  return parts.join(' · ');
};

export const FreshnessBar: React.FC = () => {
  const [status, setStatus] = useState<MarketDataStatus | null>(null);
  const [loadFailed, setLoadFailed] = useState(false);

  useEffect(() => {
    let cancelled = false;
    apiClient
      .getMarketDataStatus()
      .then((res) => {
        if (!cancelled && res.data) setStatus(res.data);
      })
      .catch(() => {
        if (!cancelled) setLoadFailed(true);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const marketOpen = Boolean(status?.market_open);
  const allProvidersDown =
    status !== null && status.providers.length > 0 && status.providers.every((p) => p.state !== 'green') && status.is_stale;

  return (
    <div className="w-full flex flex-col space-y-2 mb-4" data-testid="freshness-bar">
      {status?.is_stale && (
        <div
          data-testid="stale-data-banner"
          className="bg-warning-soft border border-warning/40 text-warning px-4 py-2 rounded text-xs flex items-center space-x-2"
        >
          <AlertTriangle className="w-4 h-4 flex-shrink-0" />
          <span className="font-medium">
            {status.prices_as_of
              ? `Prices are from ${formatDate(status.prices_as_of)}. The last completed trading day was ${formatDate(
                  status.last_completed_trading_day
                )}${status.trading_days_behind > 0 ? ` (${status.trading_days_behind} trading day${status.trading_days_behind === 1 ? '' : 's'} behind)` : ''}.`
              : 'No real end-of-day prices are stored yet.'}
            {allProvidersDown ? ' Data sources have not refreshed since then.' : ''}
          </span>
        </div>
      )}

      <div className="bg-surface border border-border rounded px-4 py-2 flex flex-wrap items-center justify-between gap-3 text-xs text-text-muted">
        {/* Market Status & Prices-as-of */}
        <div className="flex items-center space-x-4">
          <div
            className="flex items-center space-x-2"
            title={
              status && !status.holiday_calendar_loaded
                ? 'Holiday calendar not loaded: weekdays are treated as trading days.'
                : 'Based on the NSE calendar in Indian Standard Time.'
            }
          >
            <span className={`w-2 h-2 rounded-full ${marketOpen ? 'bg-success animate-pulse' : 'bg-text-subtle'}`} />
            <span className="font-medium text-text" data-testid="market-session">
              {status ? status.market_status_text : loadFailed ? 'Market status unavailable' : 'Checking market status…'}
            </span>
          </div>
          <div className="flex items-center space-x-1.5 text-text-subtle">
            <Clock className="w-3.5 h-3.5" />
            <span>
              Prices as of{' '}
              <strong className="text-text font-mono" data-testid="prices-as-of">
                {status ? status.prices_as_of ?? 'no data' : loadFailed ? 'unknown' : '…'}
              </strong>
            </span>
          </div>
        </div>

        {/* Source Health Chips */}
        <div className="flex items-center space-x-2">
          <span className="text-[11px] text-text-subtle font-medium">Data Feeds:</span>
          <span className="px-2 py-0.5 rounded bg-surface-raised border border-border text-[10px] font-mono flex items-center space-x-1 text-text">
            <ShieldCheck className="w-3 h-3 text-success" />
            <span>SEBI Filings (Audited)</span>
          </span>
          {(status?.providers ?? []).map((chip) => (
            <span
              key={chip.name}
              data-testid={`chip-${chip.name}`}
              data-state={chip.state}
              title={chipTitle(chip)}
              className={`px-2 py-0.5 rounded bg-surface-raised border border-border text-[10px] font-mono flex items-center space-x-1 ${
                chip.state === 'grey' ? 'text-text-subtle' : 'text-text'
              }`}
            >
              <span className={`w-1.5 h-1.5 rounded-full ${CHIP_DOT[chip.state]}`} />
              <span>{chip.label}</span>
            </span>
          ))}
        </div>
      </div>
    </div>
  );
};
