import React, { useState } from 'react';
import { Printer } from 'lucide-react';
import { Portfolio, portfolioApi } from '../../api/portfolioApi';
import { PracticeGoalsWidget } from './PracticeGoalsWidget';
import { HindsightStressWidget } from './HindsightStressWidget';

interface ExtrasTabProps {
  portfolio: Portfolio;
  sessionId?: string;
  /** goals: practice goals and stress replay; report: the printable self-review export */
  view?: 'goals' | 'report';
}

export const ExtrasTab: React.FC<ExtrasTabProps> = ({ portfolio, sessionId, view = 'goals' }) => {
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
      {/* Printable report (More > Report) */}
      {view === 'report' && (
      <div className="bg-surface border border-border rounded-lg p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div className="space-y-1">
          <div className="flex items-center space-x-2">
            <h3 className="text-base font-semibold text-text">Self-review report</h3>
          </div>
          <p className="text-xs text-text-muted max-w-xl">
            A printable summary of this portfolio for self-review or for a teacher. It describes what happened; it gives no scores or advice.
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
      )}

      {view === 'goals' && (
        <>
          <PracticeGoalsWidget portfolio={portfolio} sessionId={sessionId} />
          <HindsightStressWidget portfolio={portfolio} sessionId={sessionId} />
        </>
      )}
    </div>
  );
};
