import React, { useState, useEffect } from 'react';
import {
  BookOpen,
  Lock,
  Clock,
  Activity,
  Layers,
  Calendar,
} from 'lucide-react';
import { portfolioApi, Portfolio, DecisionSnapshotItem } from '../../api/portfolioApi';

interface DecisionsTabProps {
  portfolio: Portfolio;
  sessionId?: string;
  onOpenOrderTicket?: () => void;
}

const REASON_LABELS: Record<string, string> = {
  UNDERSTAND_BUSINESS: 'I understand the business',
  PRICE_RELATIVE_TO_PROFIT: 'Price relative to profit looks low',
  EXPECT_GROWTH: 'I expect growth',
  SPREAD_MONEY: 'To spread my money',
  HEARD_ABOUT_IT: 'I heard about it',
  PRICE_MOVED_RECENTLY: 'Price fell or rose recently',
  PRACTISING: 'Practising',
  OTHER: 'Other',
};

const HORIZON_LABELS: Record<string, string> = {
  DAYS: 'Days',
  WEEKS: 'Weeks',
  MONTHS: 'Months',
  NOT_SURE: 'Not sure',
};

export const DecisionsTab: React.FC<DecisionsTabProps> = ({
  portfolio,
  sessionId,
  onOpenOrderTicket,
}) => {
  const [decisions, setDecisions] = useState<DecisionSnapshotItem[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let isMounted = true;
    const fetchDecisions = async () => {
      setIsLoading(true);
      setError(null);
      try {
        const data = await portfolioApi.getDecisions(portfolio.portfolio_id, sessionId);
        if (isMounted) {
          setDecisions(data || []);
        }
      } catch (err: any) {
        if (isMounted) {
          setError(err?.message || 'Failed to load decision journal snapshots');
        }
      } finally {
        if (isMounted) {
          setIsLoading(false);
        }
      }
    };

    fetchDecisions();
    return () => {
      isMounted = false;
    };
  }, [portfolio.portfolio_id, sessionId]);

  if (isLoading) {
    return (
      <div className="space-y-4 animate-pulse">
        <div className="h-20 bg-surface rounded-lg border border-border" />
        <div className="h-40 bg-surface rounded-lg border border-border" />
        <div className="h-40 bg-surface rounded-lg border border-border" />
      </div>
    );
  }

  if (error) {
    return (
      <div className="p-4 rounded-lg bg-danger-soft border border-danger/20 text-danger text-xs">
        <strong className="block font-semibold">Error Loading Decisions</strong>
        <p className="mt-1">{error}</p>
      </div>
    );
  }

  // Summary counts
  const totalDecisions = decisions.length;
  const reasonFrequency: Record<string, number> = {};
  decisions.forEach((d) => {
    d.reasons.forEach((r) => {
      reasonFrequency[r] = (reasonFrequency[r] || 0) + 1;
    });
  });

  return (
    <div className="space-y-6 text-xs">
      {/* Header and Summary Banner */}
      <div className="bg-surface border border-border rounded-lg p-5 shadow-xs space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-3 border-b border-border">
          <div>
            <h3 className="text-sm font-semibold text-text flex items-center space-x-2">
              <BookOpen className="w-4 h-4 text-primary" />
              <span>Decision Journal & Point-in-Time Snapshots</span>
            </h3>
            <p className="text-[13px] text-text-muted mt-0.5">
              Immutable records of your reasons, thesis, and visible market context at the moment each order was executed.
            </p>
          </div>
          <div className="flex items-center space-x-2">
            <span className="px-2.5 py-1 rounded-full text-[13px] font-medium bg-primary-soft text-primary border border-primary/20">
              {totalDecisions} {totalDecisions === 1 ? 'Decision' : 'Decisions'} Captured
            </span>
          </div>
        </div>

        {/* Reason Frequency Chips */}
        {Object.keys(reasonFrequency).length > 0 && (
          <div className="pt-1">
            <span className="text-[13px] font-medium text-text-muted block mb-2">
              Most frequently cited reasons in this portfolio:
            </span>
            <div className="flex flex-wrap gap-1.5">
              {Object.entries(reasonFrequency)
                .sort((a, b) => b[1] - a[1])
                .map(([reasonKey, count]) => (
                  <span
                    key={reasonKey}
                    className="inline-flex items-center space-x-1 px-2.5 py-1 rounded-full bg-surface-raised border border-border text-[13px] text-text"
                  >
                    <span>{REASON_LABELS[reasonKey] || reasonKey}</span>
                    <span className="text-[13px] text-text-subtle font-mono font-semibold bg-surface px-1.5 py-0.2 rounded-full">
                      {count}
                    </span>
                  </span>
                ))}
            </div>
          </div>
        )}
      </div>

      {/* Decision Cards List */}
      {decisions.length === 0 ? (
        <div className="p-8 text-center bg-surface border border-dashed border-border rounded-lg space-y-3">
          <BookOpen className="w-8 h-8 text-text-subtle mx-auto" />
          <h4 className="text-xs font-semibold text-text">No Decisions Recorded Yet</h4>
          <p className="text-[13px] text-text-muted max-w-md mx-auto">
            When placing virtual orders in the Order Ticket, you can optionally capture why you made the decision,
            your expected holding horizon, and a private reflection note.
          </p>
          {onOpenOrderTicket && (
            <button
              onClick={onOpenOrderTicket}
              className="mt-2 px-3.5 py-1.5 rounded bg-primary text-primary-contrast font-medium text-xs hover:bg-primary-hover transition-colors inline-flex items-center space-x-1.5"
            >
              <span>Open Order Ticket</span>
            </button>
          )}
        </div>
      ) : (
        <div className="space-y-4">
          {decisions.map((decision) => {
            const preview = decision.preview_metrics || {};
            const isBuy = decision.side === 'BUY';
            const horizonLabel = decision.planned_holding_period
              ? HORIZON_LABELS[decision.planned_holding_period] || decision.planned_holding_period
              : null;

            return (
              <div
                key={decision.snapshot_id}
                className="bg-surface border border-border rounded-lg p-4 shadow-xs space-y-3 transition-colors hover:border-primary/40"
              >
                {/* Decision Header */}
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 pb-2.5 border-b border-border">
                  <div className="flex items-center space-x-2">
                    <span
                      className={`px-2 py-0.5 rounded text-[13px] font-semibold uppercase ${
                        isBuy
                          ? 'bg-success-soft text-success border border-success/20'
                          : 'bg-primary-soft text-primary border border-primary/20'
                      }`}
                    >
                      {decision.side}
                    </span>
                    <span className="font-bold text-text text-sm">{decision.symbol}</span>
                    <span className="text-text-muted font-mono text-xs">
                      {decision.quantity} shares @ ₹{Number(decision.price_at_order).toFixed(2)}
                    </span>
                  </div>

                  <div className="flex items-center space-x-3 text-[13px] text-text-subtle">
                    <span className="flex items-center space-x-1">
                      <Calendar className="w-3.5 h-3.5" />
                      <span>{decision.as_of_date}</span>
                    </span>
                    <span className="text-[13px] font-mono text-text-subtle">
                      Snapshot: {decision.snapshot_id.slice(0, 8)}...
                    </span>
                  </div>
                </div>

                {/* Reason Chips & Horizon */}
                <div className="space-y-1.5">
                  <div className="flex flex-wrap items-center gap-1.5">
                    {decision.reasons && decision.reasons.length > 0 ? (
                      decision.reasons.map((r) => (
                        <span
                          key={r}
                          className="px-2.5 py-0.5 rounded-full bg-primary-soft text-primary font-medium text-[13px] border border-primary/20"
                        >
                          {REASON_LABELS[r] || r}
                        </span>
                      ))
                    ) : (
                      <span className="text-text-subtle italic text-[13px]">
                        No specific reason tags selected
                      </span>
                    )}

                    {horizonLabel && (
                      <span className="px-2 py-0.5 rounded-full bg-surface-raised border border-border text-text font-medium text-[13px] flex items-center space-x-1">
                        <Clock className="w-3 h-3 text-text-subtle" />
                        <span>Planned horizon: {horizonLabel}</span>
                      </span>
                    )}
                  </div>
                </div>

                {/* Allocation Shift & Visible Metrics Snapshot */}
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3 pt-1 text-[13px]">
                  {/* Allocation Impact */}
                  <div className="p-2.5 rounded bg-surface-raised border border-border space-y-1.5">
                    <div className="flex items-center justify-between text-text-muted">
                      <span className="flex items-center space-x-1">
                        <Layers className="w-3.5 h-3.5 text-text-subtle" />
                        <span>Portfolio Allocation Impact:</span>
                      </span>
                      <span className="font-mono font-medium text-text">
                        {Number(decision.weight_before_pct).toFixed(2)}% → {Number(decision.weight_after_pct).toFixed(2)}%
                      </span>
                    </div>
                    <div className="flex items-center justify-between text-text-muted">
                      <span>Cash After Trade:</span>
                      <span className="font-mono text-text">
                        ₹{Number(decision.cash_after).toFixed(2)}
                      </span>
                    </div>
                  </div>

                  {/* Point-in-time Visible Metrics */}
                  <div className="p-2.5 rounded bg-surface-raised border border-border space-y-1.5">
                    <span className="text-text-muted font-medium flex items-center space-x-1">
                      <Activity className="w-3.5 h-3.5 text-text-subtle" />
                      <span>Context Knowable at Order Time:</span>
                    </span>
                    <div className="grid grid-cols-3 gap-1 font-mono text-[13px]">
                      {preview.high_52w != null && preview.low_52w != null && (
                        <div>
                          <span className="text-text-subtle block">52W Range</span>
                          <span className="text-text">
                            ₹{Number(preview.low_52w).toFixed(0)} - ₹{Number(preview.high_52w).toFixed(0)}
                          </span>
                        </div>
                      )}
                      {preview.volatility_annualized_pct != null && (
                        <div>
                          <span className="text-text-subtle block">Volatility</span>
                          <span className="text-text">{Number(preview.volatility_annualized_pct).toFixed(1)}%</span>
                        </div>
                      )}
                      {preview.return_1m_pct != null && (
                        <div>
                          <span className="text-text-subtle block">1M Return</span>
                          <span className={Number(preview.return_1m_pct) >= 0 ? 'text-success' : 'text-danger'}>
                            {Number(preview.return_1m_pct) >= 0 ? '+' : ''}
                            {Number(preview.return_1m_pct).toFixed(1)}%
                          </span>
                        </div>
                      )}
                    </div>
                    {Boolean(preview.fundamentals_note) && (
                      <div className="text-[13px] text-text-subtle italic">
                        {String(preview.fundamentals_note)}
                      </div>
                    )}
                  </div>
                </div>

                {/* Private Reflection Note */}
                {decision.private_note && (
                  <div className="p-2.5 rounded bg-surface border border-border/70 space-y-1">
                    <div className="flex items-center space-x-1 text-[13px] text-text-subtle font-medium">
                      <Lock className="w-3 h-3 text-text-subtle" />
                      <span>Private Note (Not sent to AI unless opted in):</span>
                    </div>
                    <p className="text-text text-[13px] italic bg-surface-raised/40 p-2 rounded">
                      "{decision.private_note}"
                    </p>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
};
