import React, { useState } from 'react';
import {
  Calculator,
  Building2,
  TrendingUp,
  Info,
  ChevronDown,
} from 'lucide-react';
import { ExampleCard, ExampleOption } from '../../api/learningApi';

interface ExampleCardViewProps {
  card: ExampleCard;
  options?: ExampleOption[];
  currentOptionId?: string;
  onSelectOption?: (optionId: string) => void;
  isLoadingOption?: boolean;
}

export const ExampleCardView: React.FC<ExampleCardViewProps> = ({
  card,
  options = [],
  currentOptionId,
  onSelectOption,
  isLoadingOption = false,
}) => {
  const [isOptionsOpen, setIsOptionsOpen] = useState(false);

  const getBadgeStyle = (badge: string) => {
    switch (badge) {
      case 'FILING_VERIFIED':
        return 'bg-success-soft text-success border-success/30';
      case 'PROVIDER_REPORTED':
        return 'bg-primary-soft text-primary border-primary/30';
      case 'SYNTHETIC':
      default:
        return 'bg-warning-soft text-warning border-warning/30';
    }
  };

  const getBadgeLabel = (badge: string) => {
    switch (badge) {
      case 'FILING_VERIFIED':
        return 'Filing Verified';
      case 'PROVIDER_REPORTED':
        return 'Exchange Provider';
      case 'SYNTHETIC':
      default:
        return 'Synthetic Baseline';
    }
  };

  return (
    <div className="mt-3 p-4 rounded-lg border border-border bg-surface-raised space-y-4">
      {/* Card Header & Stock Switcher */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2 border-b border-border pb-3">
        <div className="flex items-center space-x-2">
          <div className="p-1.5 rounded bg-primary-soft text-primary">
            <Calculator className="w-4 h-4" />
          </div>
          <div>
            <h4 className="text-xs font-semibold text-text tracking-tight flex items-center space-x-2">
              <span>{card.example_label}</span>
              <span
                className={`px-1.5 py-0.5 rounded text-[13px] font-mono border font-medium ${getBadgeStyle(
                  card.provenance_badge
                )}`}
              >
                {getBadgeLabel(card.provenance_badge)}
              </span>
            </h4>
          </div>
        </div>

        {/* Company Switcher Dropdown */}
        {options.length > 0 && onSelectOption && (
          <div className="relative">
            <button
              onClick={() => setIsOptionsOpen(!isOptionsOpen)}
              disabled={isLoadingOption}
              className="flex items-center space-x-1.5 px-2.5 py-1 rounded border border-border bg-surface hover:bg-surface-raised text-[13px] text-text transition-colors"
            >
              <Building2 className="w-3 h-3 text-text-muted" />
              <span className="font-medium">Switch Company / Example</span>
              <ChevronDown className="w-3 h-3 text-text-muted" />
            </button>

            {isOptionsOpen && (
              <div className="absolute right-0 mt-1 w-64 rounded-md border border-border bg-surface shadow-lg z-20 py-1 divide-y divide-border/50 text-xs">
                {options.map((opt) => (
                  <button
                    key={opt.option_id}
                    onClick={() => {
                      setIsOptionsOpen(false);
                      onSelectOption(opt.option_id);
                    }}
                    className={`w-full text-left px-3 py-2 hover:bg-surface-raised flex flex-col space-y-0.5 transition-colors ${
                      currentOptionId === opt.option_id ? 'bg-primary-soft/40' : ''
                    }`}
                  >
                    <span className="font-semibold text-text text-[13px]">{opt.display_name}</span>
                    <span className="text-[13px] text-text-muted">{opt.data_source_label}</span>
                  </button>
                ))}
              </div>
            )}
          </div>
        )}
      </div>

      {/* Inputs Table */}
      <div>
        <div className="text-[13px] font-semibold text-text-muted uppercase tracking-wider mb-1.5">
          Audited Inputs & Line Items
        </div>
        <div className="border border-border rounded overflow-hidden">
          <table className="w-full text-left text-xs border-collapse">
            <thead>
              <tr className="bg-surface text-text-muted text-[13px] uppercase border-b border-border">
                <th className="py-1.5 px-3 font-semibold">Metric / Variable</th>
                <th className="py-1.5 px-3 font-semibold text-right">Value</th>
                <th className="py-1.5 px-3 font-semibold text-center">Unit</th>
                <th className="py-1.5 px-3 font-semibold">Period</th>
                <th className="py-1.5 px-3 font-semibold text-right">Data Source</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border bg-surface-raised">
              {Object.entries(card.inputs).map(([key, input]) => (
                <tr key={key} className="hover:bg-surface/50">
                  <td className="py-1.5 px-3 font-medium text-text font-mono text-[13px]">
                    {key.replace(/_/g, ' ')}
                  </td>
                  <td className="py-1.5 px-3 text-right font-mono font-semibold text-text">
                    {input.value !== null && input.value !== undefined ? String(input.value) : '—'}
                  </td>
                  <td className="py-1.5 px-3 text-center text-text-muted text-[13px]">
                    {input.unit || '—'}
                  </td>
                  <td className="py-1.5 px-3 text-text-muted text-[13px]">
                    {input.period || 'Annual'}
                  </td>
                  <td className="py-1.5 px-3 text-right">
                    <span className="text-[13px] font-mono px-1.5 py-0.5 rounded bg-surface text-text-subtle border border-border">
                      {input.provenance_class || (card.is_synthetic ? 'SYNTHETIC' : 'FILING')}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Formula Steps */}
      {card.formula_steps && card.formula_steps.length > 0 && (
        <div className="p-3 rounded border border-border bg-surface space-y-1.5">
          <div className="text-[13px] font-semibold text-text-muted uppercase tracking-wider">
            Deterministic Formula Steps
          </div>
          <div className="space-y-1 font-mono text-[13px] text-text">
            {card.formula_steps.map((step, idx) => (
              <div key={idx} className="flex items-start space-x-2">
                <span className="text-text-muted">{idx + 1}.</span>
                <span>{step}</span>
              </div>
            ))}
          </div>
          {card.result_value !== null && card.result_value !== undefined && (
            <div className="pt-1.5 border-t border-border flex items-center justify-between text-xs">
              <span className="font-semibold text-text">Calculated Result:</span>
              <span className="font-mono font-bold text-primary text-sm">
                {card.result_value} {card.result_unit || ''}
              </span>
            </div>
          )}
        </div>
      )}

      {/* Historical Trend Chart (3-5 periods) */}
      {((card.historical_trend && card.historical_trend.length > 0) || (card.trend && card.trend.length > 0)) && (
        <div className="space-y-1.5">
          <div className="text-[13px] font-semibold text-text-muted uppercase tracking-wider flex items-center space-x-1.5">
            <TrendingUp className="w-3.5 h-3.5 text-primary" />
            <span>Multi-Period Historical Trend</span>
          </div>

          <div className="p-3 rounded border border-border bg-surface flex items-end space-x-4 h-28 pt-6">
            {(() => {
              const trendList = card.historical_trend || card.trend || [];
              const maxVal = Math.max(...trendList.map((t: any) => Number(t.value) || 0), 1);
              return trendList.map((pt: any, idx: number) => {
                const numVal = Number(pt.value) || 0;
                const heightPct = Math.max((numVal / maxVal) * 100, 15);
                return (
                  <div key={idx} className="flex-1 flex flex-col items-center h-full justify-end group">
                    <span className="text-[13px] font-mono text-text font-semibold mb-1 opacity-90">
                      {numVal}%
                    </span>
                    <div
                      style={{ height: `${heightPct}%` }}
                      className="w-full max-w-[40px] rounded-t bg-primary/70 group-hover:bg-primary transition-all duration-200"
                    />
                    <span className="text-[13px] font-mono text-text-muted mt-1.5">{pt.period}</span>
                  </div>
                );
              });
            })()}
          </div>
        </div>
      )}

      {/* Reading Sentences */}
      {card.reading_sentences && card.reading_sentences.length > 0 && (
        <div className="text-xs text-text leading-relaxed bg-surface/60 p-2.5 rounded border border-border/80">
          <div className="text-[13px] font-semibold text-text-muted uppercase tracking-wider mb-1">
            Interpretation in Context
          </div>
          {card.reading_sentences.map((sentence, idx) => (
            <p key={idx} className="mb-1 last:mb-0">
              {sentence}
            </p>
          ))}
        </div>
      )}

      {/* Peer Context */}
      {card.peer_context && (
        <div className="p-2 rounded border border-border bg-surface text-xs text-text flex items-center justify-between">
          <span className="text-text-muted text-[13px]">Peer Comparison:</span>
          <span className="font-medium text-text">
            {card.peer_context.peer_name} ({card.peer_context.peer_value}%) —{' '}
            <span className="text-text-muted">{card.peer_context.difference_note}</span>
          </span>
        </div>
      )}

      {/* Statutory Caveat */}
      <div className="text-[13px] text-text-subtle border-t border-border pt-2 flex items-center space-x-1">
        <Info className="w-3 h-3 text-text-muted shrink-0" />
        <span>
          Educational demonstration based on regulatory filings or baseline models. Not an investment recommendation or price target.
        </span>
      </div>
    </div>
  );
};
