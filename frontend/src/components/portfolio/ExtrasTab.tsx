import React, { useState } from 'react';
import { Printer } from 'lucide-react';
import { Portfolio, portfolioApi } from '../../api/portfolioApi';
import { PracticeGoalsWidget } from './PracticeGoalsWidget';
import { HindsightStressWidget } from './HindsightStressWidget';

interface ExtrasTabProps {
  portfolio: Portfolio;
  sessionId?: string;
}

export const ExtrasTab: React.FC<ExtrasTabProps> = ({ portfolio, sessionId }) => {
  const [isExporting, setIsExporting] = useState(false);

  const handlePrintReport = async () => {
    setIsExporting(true);
    try {
      await portfolioApi.openTeacherReportHtml(portfolio.portfolio_id, sessionId);
    } catch (err: any) {
      console.error('Failed to open teacher report', err);
      alert(`Report export failed: ${err?.message || 'Error opening report'}`);
    } finally {
      setIsExporting(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Overview & Teacher Export Banner */}
      <div className="bg-gradient-to-r from-surface to-surface-raised border border-border rounded-lg p-5 shadow-sm flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div className="space-y-1">
          <div className="flex items-center space-x-2">
            <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-primary/10 text-primary border border-primary/20">
              MODULE 4.10
            </span>
            <h3 className="text-sm font-bold text-text">Practice Goals & Historical Stress Review</h3>
          </div>
          <p className="text-xs text-text-muted max-w-xl">
            Objective checklists, historical drawdown replay, and clean printable summaries for self-review or educators. Strictly non-judgmental with zero scores or advice.
          </p>
        </div>

        <button
          onClick={handlePrintReport}
          disabled={isExporting}
          className="px-4 py-2 rounded-md bg-primary text-primary-contrast font-medium text-xs hover:bg-primary-hover transition-colors shadow-sm flex items-center space-x-2 shrink-0 self-start sm:self-center"
          title="Open printable HTML / PDF summary formatted for review"
        >
          <Printer className="w-4 h-4" />
          <span>{isExporting ? 'Generating...' : 'Teacher / Self-Review Export'}</span>
        </button>
      </div>

      {/* 1. Practice Goals Checklist */}
      <PracticeGoalsWidget portfolio={portfolio} sessionId={sessionId} />

      {/* 2. Hindsight Stress Replay View */}
      <HindsightStressWidget portfolio={portfolio} sessionId={sessionId} />
    </div>
  );
};
