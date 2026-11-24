import React from 'react';
import { Clock, ShieldCheck, AlertTriangle } from 'lucide-react';

interface FreshnessBarProps {
  lastEodDate?: string;
  isStale?: boolean;
  providerStatus?: 'ONLINE' | 'DEGRADED' | 'OUTAGE';
  onDismissAlert?: () => void;
}

export const FreshnessBar: React.FC<FreshnessBarProps> = ({
  lastEodDate = '2026-11-13',
  isStale = false,
  providerStatus = 'ONLINE',
}) => {
  // Check Indian market hours (09:15 - 15:30 IST, Mon-Fri)
  const isMarketOpen = () => {
    try {
      const now = new Date();
      // UTC + 5:30
      const utcTime = now.getTime() + now.getTimezoneOffset() * 60000;
      const istTime = new Date(utcTime + 3600000 * 5.5);
      const day = istTime.getDay();
      if (day === 0 || day === 6) return false;
      const hours = istTime.getHours();
      const minutes = istTime.getMinutes();
      const timeNum = hours * 60 + minutes;
      return timeNum >= 9 * 60 + 15 && timeNum <= 15 * 60 + 30;
    } catch {
      return false;
    }
  };

  const marketOpen = isMarketOpen();

  return (
    <div className="w-full flex flex-col space-y-2 mb-4">
      {/* Outage / Stale Banner */}
      {providerStatus === 'OUTAGE' && (
        <div
          data-testid="provider-down-banner"
          className="bg-danger-soft border border-danger/40 text-danger px-4 py-2 rounded text-xs flex items-center justify-between"
        >
          <div className="flex items-center space-x-2">
            <AlertTriangle className="w-4 h-4 flex-shrink-0" />
            <span className="font-medium">
              Market Data Outage: Primary broker feed is currently unavailable. Displaying cached EOD metrics with Provider-Reported provenance.
            </span>
          </div>
          <span className="font-mono text-[10px] uppercase tracking-wider">Fallback Mode Active</span>
        </div>
      )}

      {isStale && providerStatus !== 'OUTAGE' && (
        <div
          data-testid="stale-data-banner"
          className="bg-warning-soft border border-warning/40 text-warning px-4 py-2 rounded text-xs flex items-center space-x-2"
        >
          <AlertTriangle className="w-4 h-4 flex-shrink-0" />
          <span className="font-medium">
            Stale Data Notice: One or more data providers have not published refreshed closing bars for today. Metrics carry STALE quality flags.
          </span>
        </div>
      )}

      {/* Status Bar */}
      <div className="bg-surface border border-border rounded px-4 py-2 flex flex-wrap items-center justify-between gap-3 text-xs text-text-muted">
        {/* Market Status & EOD Date */}
        <div className="flex items-center space-x-4">
          <div className="flex items-center space-x-2">
            <span
              className={`w-2 h-2 rounded-full ${
                marketOpen ? 'bg-success animate-pulse' : 'bg-text-subtle'
              }`}
            />
            <span className="font-medium text-text">
              {marketOpen ? 'Indian Markets Open (NSE/BSE)' : 'Indian Markets Closed'}
            </span>
          </div>
          <div className="flex items-center space-x-1.5 text-text-subtle">
            <Clock className="w-3.5 h-3.5" />
            <span>Last EOD Settlement: <strong className="text-text font-mono">{lastEodDate}</strong></span>
          </div>
        </div>

        {/* Source Health Chips */}
        <div className="flex items-center space-x-2">
          <span className="text-[11px] text-text-subtle font-medium">Data Feeds:</span>
          <span className="px-2 py-0.5 rounded bg-surface-raised border border-border text-[10px] font-mono flex items-center space-x-1 text-text">
            <ShieldCheck className="w-3 h-3 text-success" />
            <span>SEBI Filings (Audited)</span>
          </span>
          <span className="px-2 py-0.5 rounded bg-surface-raised border border-border text-[10px] font-mono flex items-center space-x-1 text-text">
            <span className="w-1.5 h-1.5 rounded-full bg-success" />
            <span>Angel One (Direct)</span>
          </span>
          <span className="px-2 py-0.5 rounded bg-surface-raised border border-border text-[10px] font-mono flex items-center space-x-1 text-text-subtle">
            <span>Yahoo (Fallback)</span>
          </span>
        </div>
      </div>
    </div>
  );
};
