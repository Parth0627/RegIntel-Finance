import React, { useEffect, useState } from 'react';
import { CheckCircle2, Clock, AlertCircle, ShieldCheck, Target, RefreshCw } from 'lucide-react';
import { Portfolio, PracticeGoalItem, PracticeGoalsResponse, portfolioApi } from '../../api/portfolioApi';

interface PracticeGoalsWidgetProps {
  portfolio: Portfolio;
  sessionId?: string;
}

export const PracticeGoalsWidget: React.FC<PracticeGoalsWidgetProps> = ({ portfolio, sessionId }) => {
  const [data, setData] = useState<PracticeGoalsResponse | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const fetchGoals = async () => {
    setIsLoading(true);
    setError(null);
    try {
      const resp = await portfolioApi.getPracticeGoals(portfolio.portfolio_id, sessionId);
      setData(resp);
    } catch (err: any) {
      console.warn('Goals fetch error', err);
      setError(err?.message || 'Could not load practice goals.');
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    fetchGoals();
  }, [portfolio.portfolio_id, sessionId]);

  const getStatusBadge = (status: PracticeGoalItem['status']) => {
    switch (status) {
      case 'MET':
        return (
          <span className="inline-flex items-center space-x-1 px-2 py-0.5 rounded text-[11px] font-semibold bg-success/10 text-success border border-success/20">
            <CheckCircle2 className="w-3 h-3" />
            <span>Target Reached</span>
          </span>
        );
      case 'IN_PROGRESS':
        return (
          <span className="inline-flex items-center space-x-1 px-2 py-0.5 rounded text-[11px] font-semibold bg-primary/10 text-primary border border-primary/20">
            <Clock className="w-3 h-3" />
            <span>In Progress</span>
          </span>
        );
      case 'NOT_MET':
      default:
        return (
          <span className="inline-flex items-center space-x-1 px-2 py-0.5 rounded text-[11px] font-semibold bg-surface-raised text-text-muted border border-border">
            <AlertCircle className="w-3 h-3" />
            <span>Not Met</span>
          </span>
        );
    }
  };

  return (
    <div className="bg-surface border border-border rounded-lg p-5 shadow-sm space-y-4">
      <div className="flex items-center justify-between pb-3 border-b border-border">
        <div className="flex items-center space-x-2">
          <Target className="w-5 h-5 text-primary" />
          <div>
            <h3 className="text-sm font-semibold text-text">Practice Goals Library</h3>
            <p className="text-[11px] text-text-muted">
              Objective self-checklists for structured portfolio discipline. Zero scores, points, or gamification.
            </p>
          </div>
        </div>
        <button
          onClick={fetchGoals}
          disabled={isLoading}
          className="p-1.5 rounded hover:bg-surface-raised border border-border text-text-muted hover:text-text transition-colors"
          title="Refresh goals evaluation"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${isLoading ? 'animate-spin' : ''}`} />
        </button>
      </div>

      {error ? (
        <div className="p-3 rounded bg-danger/10 border border-danger/20 text-xs text-danger flex items-center justify-between">
          <span>{error}</span>
          <button onClick={fetchGoals} className="underline font-semibold ml-2">Retry</button>
        </div>
      ) : isLoading && !data ? (
        <div className="p-6 text-center text-xs text-text-muted animate-pulse">
          Evaluating portfolio practice checklists...
        </div>
      ) : data ? (
        <div className="space-y-3">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {data.goals.map((goal) => (
              <div
                key={goal.id}
                className="p-3.5 rounded-lg bg-surface-raised border border-border space-y-2 hover:border-primary/30 transition-colors"
              >
                <div className="flex items-start justify-between">
                  <div>
                    <span className="text-[10px] font-mono text-text-subtle uppercase tracking-wider">
                      {goal.category}
                    </span>
                    <h4 className="text-xs font-semibold text-text">{goal.title}</h4>
                  </div>
                  {getStatusBadge(goal.status)}
                </div>

                <p className="text-[11px] text-text-muted leading-relaxed">
                  {goal.description}
                </p>

                <div className="pt-2 border-t border-border/60 text-[11px] space-y-1">
                  <div className="flex items-center justify-between">
                    <span className="text-text-subtle">Criteria:</span>
                    <span className="font-medium text-text">{goal.target_description}</span>
                  </div>
                  <div className="flex items-center justify-between">
                    <span className="text-text-subtle">Current Status:</span>
                    <span className="font-mono font-semibold text-text">{goal.current_value_display}</span>
                  </div>
                  <div className="text-[11px] text-text-muted mt-1 bg-surface/50 p-2 rounded border border-border/40">
                    {goal.explanation}
                  </div>
                </div>
              </div>
            ))}
          </div>

          <div className="p-2.5 rounded bg-surface-raised/60 border border-border text-[11px] text-text-subtle flex items-center space-x-2">
            <ShieldCheck className="w-3.5 h-3.5 text-primary shrink-0" />
            <span>{data.disclaimer}</span>
          </div>
        </div>
      ) : null}
    </div>
  );
};
