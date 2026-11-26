import React, { useEffect, useState } from 'react';
import {
  AlertTriangle,
  History,
  ShieldAlert,
  Info,
  RefreshCw,
  BarChart2,
  Calendar,
} from 'lucide-react';
import {
  HindsightScenarioResult,
  HindsightStressResponse,
  Portfolio,
  portfolioApi,
} from '../../api/portfolioApi';

interface HindsightStressWidgetProps {
  portfolio: Portfolio;
  sessionId?: string;
}

export const HindsightStressWidget: React.FC<HindsightStressWidgetProps> = ({ portfolio, sessionId }) => {
  const [data, setData] = useState<HindsightStressResponse | null>(null);
  const [selectedScenarioId, setSelectedScenarioId] = useState<string>('covid_crash_2020');
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const fetchStress = async () => {
    setIsLoading(true);
    setError(null);
    try {
      const resp = await portfolioApi.getHindsightStress(portfolio.portfolio_id, sessionId);
      setData(resp);
      if (resp.scenarios.length > 0 && !resp.scenarios.some((s) => s.scenario_id === selectedScenarioId)) {
        setSelectedScenarioId(resp.scenarios[0].scenario_id);
      }
    } catch (err: any) {
      console.warn('Hindsight stress fetch error', err);
      setError(err?.message || 'Could not evaluate historical stress view.');
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    fetchStress();
  }, [portfolio.portfolio_id, sessionId]);

  const activeScenario: HindsightScenarioResult | undefined = data?.scenarios.find(
    (s) => s.scenario_id === selectedScenarioId
  ) || data?.scenarios[0];

  return (
    <div className="bg-surface border border-border rounded-lg p-5 shadow-sm space-y-4">
      {/* Header */}
      <div className="flex items-center justify-between pb-3 border-b border-border">
        <div className="flex items-center space-x-2">
          <History className="w-5 h-5 text-primary" />
          <div>
            <h3 className="text-sm font-semibold text-text">Hindsight Stress View</h3>
            <p className="text-[13px] text-text-muted">
              "How would this mix have behaved during past falls?" Evaluated over major historical market drawdowns.
            </p>
          </div>
        </div>
        <button
          onClick={fetchStress}
          disabled={isLoading}
          className="p-1.5 rounded hover:bg-surface-raised border border-border text-text-muted hover:text-text transition-colors"
          title="Refresh historical stress analysis"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${isLoading ? 'animate-spin' : ''}`} />
        </button>
      </div>

      {/* Mandatory Disclaimer Badge */}
      <div className="p-2.5 rounded bg-amber-500/10 border border-amber-500/20 text-xs text-amber-700 dark:text-amber-300 flex items-center space-x-2">
        <ShieldAlert className="w-4 h-4 shrink-0" />
        <span>
          <strong>Looking back, not a forecast.</strong> Past or simulated movements do not predict future performance. Uses current asset allocation weights.
        </span>
      </div>

      {error ? (
        <div className="p-3 rounded bg-danger/10 border border-danger/20 text-xs text-danger flex items-center justify-between">
          <span>{error}</span>
          <button onClick={fetchStress} className="underline font-semibold ml-2">Retry</button>
        </div>
      ) : isLoading && !data ? (
        <div className="p-6 text-center text-xs text-text-muted animate-pulse">
          Simulating historical market shock trajectories...
        </div>
      ) : data && activeScenario ? (
        <div className="space-y-4">
          {/* Scenario Selector Tabs */}
          <div className="flex items-center space-x-2 overflow-x-auto pb-1">
            {data.scenarios.map((scen) => {
              const isSelected = scen.scenario_id === selectedScenarioId;
              return (
                <button
                  key={scen.scenario_id}
                  onClick={() => setSelectedScenarioId(scen.scenario_id)}
                  className={`px-3 py-1.5 rounded-md text-xs font-medium border transition-colors whitespace-nowrap flex items-center space-x-1.5 ${
                    isSelected
                      ? 'bg-primary text-primary-contrast border-primary shadow-sm'
                      : 'bg-surface-raised border-border text-text-muted hover:text-text hover:bg-surface'
                  }`}
                >
                  <Calendar className="w-3.5 h-3.5" />
                  <span>{scen.name}</span>
                  {scen.data_completeness === 'INSUFFICIENT_DATA' && (
                    <span className="w-1.5 h-1.5 rounded-full bg-amber-400" title="Missing some stock bars" />
                  )}
                </button>
              );
            })}
          </div>

          {/* Active Scenario Card */}
          <div className="p-4 rounded-lg bg-surface-raised border border-border space-y-4">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
              <div>
                <h4 className="text-sm font-semibold text-text">{activeScenario.name}</h4>
                <p className="text-[13px] text-text-muted">{activeScenario.description}</p>
                <div className="text-[13px] font-mono text-text-subtle mt-0.5">
                  Window: {activeScenario.period_start} to {activeScenario.period_end}
                </div>
              </div>

              <div>
                {activeScenario.data_completeness === 'FULL_DATA' ? (
                  <span className="inline-flex items-center space-x-1 px-2 py-0.5 rounded text-[13px] font-medium bg-success/10 text-success border border-success/20">
                    <span>Complete Historical Data</span>
                  </span>
                ) : (
                  <span className="inline-flex items-center space-x-1 px-2 py-0.5 rounded text-[13px] font-medium bg-amber-500/10 text-amber-600 dark:text-amber-400 border border-amber-500/20">
                    <AlertTriangle className="w-3 h-3" />
                    <span>Incomplete Data ({activeScenario.missing_symbols.join(', ')})</span>
                  </span>
                )}
              </div>
            </div>

            {/* Performance Comparison KPI Grid */}
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 pt-2 border-t border-border/60">
              <div className="p-3 rounded bg-surface border border-border">
                <span className="text-[13px] text-text-subtle uppercase tracking-wider block">Nifty 50 Index</span>
                <span className="text-base font-bold font-mono text-danger">
                  {activeScenario.market_return_pct > 0 ? '+' : ''}{activeScenario.market_return_pct.toFixed(1)}%
                </span>
                <span className="text-[13px] text-text-muted block mt-0.5">Market drawdown</span>
              </div>

              <div className="p-3 rounded bg-surface border border-border">
                <span className="text-[13px] text-text-subtle uppercase tracking-wider block">Your Exact Mix</span>
                <span
                  className={`text-base font-bold font-mono ${
                    activeScenario.portfolio_return_pct === null
                      ? 'text-text-muted'
                      : (activeScenario.portfolio_return_pct || 0) >= 0
                      ? 'text-success'
                      : 'text-danger'
                  }`}
                >
                  {activeScenario.portfolio_return_pct !== null
                    ? `${(activeScenario.portfolio_return_pct || 0) > 0 ? '+' : ''}${(activeScenario.portfolio_return_pct || 0).toFixed(1)}%`
                    : 'N/A (Missing data)'}
                </span>
                <span className="text-[13px] text-text-muted block mt-0.5">Holding-weighted replay</span>
              </div>

              <div className="p-3 rounded bg-surface border border-border">
                <span className="text-[13px] text-text-subtle uppercase tracking-wider block">Relative Difference</span>
                <span
                  className={`text-base font-bold font-mono ${
                    activeScenario.difference_pct === null
                      ? 'text-text-muted'
                      : (activeScenario.difference_pct || 0) >= 0
                      ? 'text-success'
                      : 'text-danger'
                  }`}
                >
                  {activeScenario.difference_pct !== null
                    ? `${(activeScenario.difference_pct || 0) > 0 ? '+' : ''}${(activeScenario.difference_pct || 0).toFixed(1)} pts`
                    : '-'}
                </span>
                <span className="text-[13px] text-text-muted block mt-0.5">Relative cushion vs benchmark</span>
              </div>
            </div>

            {/* Plain Reading Explanation */}
            <div className="p-3 rounded bg-surface border border-border text-xs text-text-muted leading-relaxed flex items-start space-x-2">
              <Info className="w-4 h-4 text-primary shrink-0 mt-0.5" />
              <span>{activeScenario.reading}</span>
            </div>

            {/* Holdings Impact Table */}
            {activeScenario.holdings_impact.length > 0 && (
              <div className="space-y-2 pt-2 border-t border-border/60">
                <div className="flex items-center space-x-1.5 text-xs font-semibold text-text">
                  <BarChart2 className="w-3.5 h-3.5 text-primary" />
                  <span>Holding Level Performance in this Window</span>
                </div>
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead>
                      <tr className="border-b border-border text-[13px] text-text-subtle">
                        <th className="py-1.5 px-2">Symbol</th>
                        <th className="py-1.5 px-2 text-right">Current Weight</th>
                        <th className="py-1.5 px-2 text-right">Window Return</th>
                        <th className="py-1.5 px-2">Data Status</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-border/40 font-mono">
                      {activeScenario.holdings_impact.map((h) => (
                        <tr key={h.symbol} className="hover:bg-surface/50">
                          <td className="py-1.5 px-2 font-sans font-semibold text-text">{h.symbol}</td>
                          <td className="py-1.5 px-2 text-right text-text-muted">{h.weight_pct.toFixed(1)}%</td>
                          <td
                            className={`py-1.5 px-2 text-right font-semibold ${
                              h.return_pct === null
                                ? 'text-text-muted'
                                : (h.return_pct || 0) >= 0
                                ? 'text-success'
                                : 'text-danger'
                            }`}
                          >
                            {h.return_pct !== null ? `${(h.return_pct || 0) > 0 ? '+' : ''}${h.return_pct.toFixed(1)}%` : '-'}
                          </td>
                          <td className="py-1.5 px-2 font-sans text-[13px]">
                            {h.data_available ? (
                              <span className="text-success">Available</span>
                            ) : (
                              <span className="text-amber-500 font-medium">{h.note || 'Missing bars'}</span>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}
          </div>
        </div>
      ) : null}
    </div>
  );
};
