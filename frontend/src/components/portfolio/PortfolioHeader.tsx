import React, { useState } from 'react';
import {
  ShieldAlert,
  Plus,
  Trash2,
  TrendingUp,
  Wallet,
  ArrowUpRight,
  ArrowDownRight,
  FileSpreadsheet,
  FileCode,
  Info,
  Printer,
} from 'lucide-react';
import { Portfolio, PortfolioAnalytics, portfolioApi } from '../../api/portfolioApi';

interface PortfolioHeaderProps {
  portfolios: Portfolio[];
  selectedPortfolio: Portfolio | null;
  analytics: PortfolioAnalytics | null;
  onSelectPortfolio: (portfolio: Portfolio) => void;
  onCreateClick: () => void;
  onDeleteClick: () => void;
  onTradeClick: () => void;
  sessionId?: string;
}

export const PortfolioHeader: React.FC<PortfolioHeaderProps> = ({
  portfolios,
  selectedPortfolio,
  analytics,
  onSelectPortfolio,
  onCreateClick,
  onDeleteClick,
  onTradeClick,
  sessionId,
}) => {
  const [isExporting, setIsExporting] = useState(false);
  const [exportNotice, setExportNotice] = useState<string | null>(null);

  const handleDownload = async (format: 'pack' | 'ledger') => {
    if (!selectedPortfolio || isExporting) return;
    setIsExporting(true);
    setExportNotice(`Preparing ${format === 'pack' ? 'Session Fact Pack JSON' : 'Ledger Audit JSON'}...`);
    try {
      await portfolioApi.downloadExport(selectedPortfolio.portfolio_id, format, sessionId);
      setExportNotice(`${format === 'pack' ? 'Fact pack' : 'Ledger'} downloaded successfully.`);
      setTimeout(() => setExportNotice(null), 3000);
    } catch (err: any) {
      setExportNotice(`Export failed: ${err?.message || 'Error downloading file'}`);
      setTimeout(() => setExportNotice(null), 4000);
    } finally {
      setIsExporting(false);
    }
  };

  const handleTeacherPrint = async () => {
    if (!selectedPortfolio || isExporting) return;
    setIsExporting(true);
    setExportNotice('Opening printable Teacher / Self-Review Report...');
    try {
      await portfolioApi.openTeacherReportHtml(selectedPortfolio.portfolio_id, sessionId);
      setTimeout(() => setExportNotice(null), 3000);
    } catch (err: any) {
      setExportNotice(`Print report failed: ${err?.message || 'Error opening report'}`);
      setTimeout(() => setExportNotice(null), 4000);
    } finally {
      setIsExporting(false);
    }
  };

  const startingCash = Number(selectedPortfolio?.starting_cash || 1000000.0);
  const currentCash = Number(selectedPortfolio?.cash ?? startingCash);
  const totalEquity = Number(analytics?.total_equity ?? currentCash);
  const totalReturnAmount = totalEquity - startingCash;
  const totalReturnPct = (totalReturnAmount / startingCash) * 100;

  const isPositive = totalReturnAmount >= 0;

  return (
    <div className="space-y-4">
      {/* Persistent Legal / Educational Notice */}
      <div className="p-3 rounded-lg bg-surface-raised border border-border flex items-center justify-between text-xs">
        <div className="flex items-center space-x-2 text-text-muted">
          <ShieldAlert className="w-4 h-4 text-primary shrink-0" />
          <span>
            <strong className="text-text font-semibold">Educational Practice Simulator:</strong> Virtual money for learning. Not investment advice. Past or simulated results do not indicate future returns.
          </span>
        </div>
        <div className="text-[13px] font-mono text-text-subtle hidden sm:block">
          Starting Balance: ₹10,00,000.00 Fixed
        </div>
      </div>

      {/* Main Bar: Selector, Capital Stats, and Actions */}
      <div className="bg-surface border border-border rounded-lg p-5 shadow-sm space-y-4">
        {/* Top Controls Row */}
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
          {/* Portfolio Switcher */}
          <div className="flex items-center space-x-3">
            <div className="flex flex-col">
              <span className="text-[13px] uppercase font-mono tracking-wider text-text-subtle mb-1">
                Active Simulation Portfolio
              </span>
              <div className="flex items-center space-x-2">
                <select
                  value={selectedPortfolio?.portfolio_id || ''}
                  onChange={(e) => {
                    const p = portfolios.find((item) => item.portfolio_id === e.target.value);
                    if (p) onSelectPortfolio(p);
                  }}
                  className="px-3 py-1.5 rounded bg-surface-raised border border-border text-text font-medium text-xs focus:outline-none focus:ring-1 focus:ring-primary min-w-[200px]"
                  aria-label="Select active virtual portfolio"
                >
                  {portfolios.map((p, idx) => (
                    <option key={p.portfolio_id} value={p.portfolio_id}>
                      Portfolio {idx + 1} ({p.portfolio_id.slice(0, 8)}...)
                    </option>
                  ))}
                  {portfolios.length === 0 && (
                    <option value="" disabled>
                      No portfolios found
                    </option>
                  )}
                </select>

                <button
                  onClick={onCreateClick}
                  className="p-1.5 rounded border border-border bg-surface-raised hover:bg-surface text-text hover:text-primary transition-colors"
                  title="Create new virtual portfolio"
                  aria-label="Create new virtual portfolio"
                >
                  <Plus className="w-3.5 h-3.5" />
                </button>

                {selectedPortfolio && (
                  <button
                    onClick={onDeleteClick}
                    className="p-1.5 rounded border border-border bg-surface-raised hover:bg-danger-soft text-text-muted hover:text-danger transition-colors"
                    title="Delete this portfolio"
                    aria-label="Delete this portfolio"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                )}
              </div>
            </div>
          </div>

          {/* Action Buttons */}
          <div className="flex flex-wrap items-center gap-2">
            <button
              onClick={onTradeClick}
              disabled={!selectedPortfolio}
              className="px-4 py-2 rounded bg-primary text-primary-contrast font-medium text-xs hover:bg-primary-hover transition-colors flex items-center space-x-1.5 shadow-sm disabled:opacity-50"
            >
              <span>Trade Order</span>
            </button>

            {/* Export Buttons */}
            <div className="flex items-center space-x-1 border border-border rounded p-0.5 bg-surface-raised">
              <button
                onClick={() => handleDownload('pack')}
                disabled={!selectedPortfolio || isExporting}
                className="px-2.5 py-1.5 rounded text-text font-medium text-xs hover:bg-surface transition-colors flex items-center space-x-1 disabled:opacity-50"
                title="Download compact JSON fact pack used by AI debrief (zero PII)"
              >
                <FileCode className="w-3.5 h-3.5 text-primary" />
                <span>Session JSON</span>
              </button>
              <div className="w-[1px] h-4 bg-border" />
              <button
                onClick={() => handleDownload('ledger')}
                disabled={!selectedPortfolio || isExporting}
                className="px-2.5 py-1.5 rounded text-text font-medium text-xs hover:bg-surface transition-colors flex items-center space-x-1 disabled:opacity-50"
                title="Download double-entry ledger transactions and execution order history"
              >
                <FileSpreadsheet className="w-3.5 h-3.5 text-primary" />
                <span>Ledger JSON</span>
              </button>
              <div className="w-[1px] h-4 bg-border" />
              <button
                onClick={handleTeacherPrint}
                disabled={!selectedPortfolio || isExporting}
                className="px-2.5 py-1.5 rounded text-text font-medium text-xs hover:bg-surface transition-colors flex items-center space-x-1 disabled:opacity-50"
                title="Open clean printable summary for teacher or self-review with decision journal and disclaimers"
              >
                <Printer className="w-3.5 h-3.5 text-primary" />
                <span>Printable Report</span>
              </button>
            </div>
          </div>
        </div>

        {exportNotice && (
          <div className="px-3 py-1.5 rounded bg-surface-raised border border-border text-[13px] text-text-muted animate-fade-in flex items-center space-x-2">
            <Info className="w-3.5 h-3.5 text-primary" />
            <span>{exportNotice}</span>
          </div>
        )}

        {/* Capital & Valuation Overview Metric Cards */}
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3 pt-2 border-t border-border">
          {/* Total Equity */}
          <div className="p-3 rounded-lg bg-surface-raised border border-border">
            <div className="flex items-center justify-between text-text-subtle text-[13px] mb-1">
              <span>Total Equity</span>
              <TrendingUp className="w-3.5 h-3.5" />
            </div>
            <div data-kpi className="text-[32px] leading-[40px] font-semibold tabular-nums tracking-tight text-text">
              ₹{totalEquity.toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
            </div>
            <div className="text-[13px] text-text-subtle mt-0.5">
              Cash + Mark-to-market stocks
            </div>
          </div>

          {/* Cash Balance */}
          <div className="p-3 rounded-lg bg-surface-raised border border-border">
            <div className="flex items-center justify-between text-text-subtle text-[13px] mb-1">
              <span>Available Cash</span>
              <Wallet className="w-3.5 h-3.5" />
            </div>
            <div data-kpi className="text-[32px] leading-[40px] font-semibold tabular-nums tracking-tight text-text">
              ₹{currentCash.toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
            </div>
            <div className="text-[13px] text-text-subtle mt-0.5">
              Unallocated liquidity
            </div>
          </div>

          {/* Total Return Amount */}
          <div className="p-3 rounded-lg bg-surface-raised border border-border">
            <div className="flex items-center justify-between text-text-subtle text-[13px] mb-1">
              <span>Return (Amount)</span>
              {isPositive ? (
                <ArrowUpRight className="w-3.5 h-3.5 text-success" />
              ) : (
                <ArrowDownRight className="w-3.5 h-3.5 text-danger" />
              )}
            </div>
            <div
              data-kpi className={`text-[32px] leading-[40px] font-semibold tabular-nums tracking-tight ${
                isPositive ? 'text-success' : 'text-danger'
              }`}
            >
              {isPositive ? '+' : '-'}₹
              {Math.abs(totalReturnAmount).toLocaleString('en-IN', {
                minimumFractionDigits: 2,
                maximumFractionDigits: 2,
              })}
            </div>
            <div className="text-[13px] text-text-subtle mt-0.5">
              Net of execution fees
            </div>
          </div>

          {/* Total Return Percentage */}
          <div className="p-3 rounded-lg bg-surface-raised border border-border">
            <div className="flex items-center justify-between text-text-subtle text-[13px] mb-1">
              <span title="Today's portfolio value divided by the starting value, minus one, shown as a percentage" className="cursor-help underline decoration-dotted underline-offset-4">
                Return (percentage)
              </span>
            </div>
            <div
              data-kpi className={`text-[32px] leading-[40px] font-semibold tabular-nums tracking-tight ${
                isPositive ? 'text-success' : 'text-danger'
              }`}
            >
              {isPositive ? '+' : ''}
              {totalReturnPct.toFixed(2)}%
            </div>
            <div className="text-[13px] text-text-subtle mt-0.5">
              On ₹10.0L initial capital
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
