import React from 'react';
import { ExternalLink, HelpCircle, Layers } from 'lucide-react';
import { HoldingAnalytics } from '../../api/portfolioApi';

interface HoldingsTableProps {
  holdings: HoldingAnalytics[];
  onOpenExplain: (termId: string, title?: string) => void;
  onNavigateToStock: (symbol: string) => void;
}

export const HoldingsTable: React.FC<HoldingsTableProps> = ({
  holdings,
  onOpenExplain,
  onNavigateToStock,
}) => {
  if (holdings.length === 0) {
    return (
      <div className="p-8 rounded-lg bg-surface border border-border text-center space-y-3">
        <div className="w-10 h-10 rounded-full bg-surface-raised border border-border flex items-center justify-center mx-auto text-text-subtle">
          <Layers className="w-5 h-5" />
        </div>
        <div className="space-y-1">
          <h4 className="text-sm font-semibold text-text">No Active Equity Positions</h4>
          <p className="text-xs text-text-muted max-w-md mx-auto">
            Your portfolio capital is currently 100% in cash. Use the &ldquo;Trade Order&rdquo; button above to submit a simulated BUY order and acquire shares.
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="bg-surface border border-border rounded-lg overflow-hidden shadow-sm">
      <div className="px-5 py-3 border-b border-border bg-surface-raised flex items-center justify-between">
        <div className="flex items-center space-x-2">
          <h3 className="text-sm font-semibold text-text">Active Equity Holdings</h3>
          <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-surface border border-border text-text-muted">
            {holdings.length} {holdings.length === 1 ? 'position' : 'positions'}
          </span>
        </div>
        <div className="flex items-center space-x-2 text-[11px] text-text-subtle">
          <span>Weighted-Average Cost Accounting</span>
          <button
            onClick={() => onOpenExplain('realized-and-unrealized-profit', 'Unrealized P/L')}
            className="text-primary hover:underline flex items-center space-x-1"
            title="Explain unrealized profit & loss calculation"
          >
            <HelpCircle className="w-3.5 h-3.5" />
            <span>Explain P/L</span>
          </button>
        </div>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-left border-collapse text-xs">
          <thead>
            <tr className="border-b border-border bg-surface text-text-muted text-[11px]">
              <th scope="col" className="px-5 py-2.5 font-medium">Security</th>
              <th scope="col" className="px-4 py-2.5 font-medium text-right">Shares</th>
              <th scope="col" className="px-4 py-2.5 font-medium text-right">Avg Cost</th>
              <th scope="col" className="px-4 py-2.5 font-medium text-right">Last Price</th>
              <th scope="col" className="px-4 py-2.5 font-medium text-right">
                <a href="/terms?term=market%20capitalisation" className="hover:text-primary hover:underline inline-flex items-center space-x-1" title="Learn what Market Value means">
                  <span>Market Value</span>
                </a>
              </th>
              <th scope="col" className="px-4 py-2.5 font-medium text-right">
                <a href="/terms?term=position%20sizing" className="hover:text-primary hover:underline inline-flex items-center space-x-1" title="Learn what Portfolio Weight means">
                  <span>Weight</span>
                </a>
              </th>
              <th scope="col" className="px-5 py-2.5 font-medium text-right">
                <a href="/terms?term=unrealized%20profit" className="hover:text-primary hover:underline inline-flex items-center space-x-1" title="Learn what Unrealized P/L means">
                  <span>Unrealized P/L</span>
                </a>
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-border font-mono">
            {holdings.map((h) => {
              const pnl = Number(h.unrealized_pnl || 0);
              const pnlPct = Number(h.unrealized_pnl_pct || 0);
              const isProfit = pnl >= 0;

              return (
                <tr key={h.symbol} className="hover:bg-surface-raised transition-colors">
                  <td className="px-5 py-3 font-sans">
                    <div className="flex items-center space-x-1.5">
                      <button
                        onClick={() => onNavigateToStock(h.symbol)}
                        className="font-semibold text-text hover:text-primary hover:underline flex items-center space-x-1"
                        title={`View ${h.symbol} stock intelligence`}
                      >
                        <span>{h.symbol}</span>
                        <ExternalLink className="w-3 h-3 text-text-subtle" />
                      </button>
                    </div>
                  </td>
                  <td className="px-4 py-3 text-right text-text">{h.quantity}</td>
                  <td className="px-4 py-3 text-right text-text">₹{Number(h.avg_cost).toFixed(2)}</td>
                  <td className="px-4 py-3 text-right text-text">
                    {h.last_price !== null ? (
                      <div>
                        <span>₹{Number(h.last_price).toFixed(2)}</span>
                        {h.quote_date && (
                          <span className="text-[10px] text-text-subtle font-sans block">
                            {h.quote_date}
                          </span>
                        )}
                      </div>
                    ) : (
                      <span className="text-text-subtle text-[11px] font-sans">Unavailable</span>
                    )}
                  </td>
                  <td className="px-4 py-3 text-right font-semibold text-text">
                    ₹{Number(h.market_value).toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                  </td>
                  <td className="px-4 py-3 text-right text-text-muted">
                    {Number(h.allocation_pct).toFixed(2)}%
                  </td>
                  <td className="px-5 py-3 text-right font-medium">
                    <span className={isProfit ? 'text-success' : 'text-danger'}>
                      {isProfit ? '+' : ''}₹{Math.abs(pnl).toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                    </span>
                    <span className={`text-[10px] block ${isProfit ? 'text-success' : 'text-danger'}`}>
                      {isProfit ? '+' : ''}{pnlPct.toFixed(2)}%
                    </span>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
};
