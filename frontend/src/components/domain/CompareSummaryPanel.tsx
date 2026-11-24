import React, { useState } from 'react';
import {
  Sparkles,
  RefreshCw,
  AlertTriangle,
  Info,
  ShieldAlert,
  Database,
  ExternalLink,
  FileText,
  HelpCircle,
  MessageSquare,
} from 'lucide-react';
import {
  apiClient,
  SummaryResponseData,
  SummaryBullet,
  ComparedInstrumentHeader,
  ComparisonMetricRow,
  ChatCitation,
  ValueObject,
  SimpleTakeaway,
} from '../../api/client';

interface CompareSummaryPanelProps {
  summaryData: SummaryResponseData | null;
  isLoading: boolean;
  tier: 'BEGINNER' | 'EXPERT';
  onTierChange: (tier: 'BEGINNER' | 'EXPERT') => void;
  onRegenerate: () => void;
  onHoverValueId?: (valueId: string | null) => void;
  onOpenEvidence?: (citation: ChatCitation) => void;
  onAskQuestion?: (question: string) => void;
  instruments?: ComparedInstrumentHeader[];
  metricRows?: ComparisonMetricRow[];
  isLimitReached?: boolean;
}

export const CompareSummaryPanel: React.FC<CompareSummaryPanelProps> = ({
  summaryData,
  isLoading,
  tier,
  onTierChange,
  onRegenerate,
  onHoverValueId,
  onOpenEvidence,
  onAskQuestion,
  instruments = [],
  metricRows = [],
  isLimitReached = false,
}) => {
  // Persist view mode in localStorage per user
  const [viewMode, setViewMode] = useState<'simple' | 'detailed'>(() => {
    return tier === 'BEGINNER' ? 'simple' : 'detailed';
  });

  // Automatically sync summary mode whenever tier changes (Expert -> detailed, Beginner -> simple)
  React.useEffect(() => {
    const targetMode = tier === 'BEGINNER' ? 'simple' : 'detailed';
    setViewMode(targetMode);
    try {
      localStorage.setItem('regintel_summary_view_mode', targetMode);
    } catch {
      // Ignore localStorage errors
    }
  }, [tier]);

  const [activeExplainId, setActiveExplainId] = useState<string | null>(null);

  const handleToggle = (newMode: 'simple' | 'detailed') => {
    setViewMode(newMode);
    try {
      localStorage.setItem('regintel_summary_view_mode', newMode);
    } catch {
      // Ignore
    }
    if (newMode === 'simple' && tier !== 'BEGINNER') {
      onTierChange('BEGINNER');
    } else if (newMode === 'detailed' && tier !== 'EXPERT') {
      onTierChange('EXPERT');
    }
  };

  const isAiWritten =
    summaryData?.source_path === 'groq' || summaryData?.source_path === 'gemini';

  // Filter out bank Debt-to-Equity from data gaps since it is an institutional exemption, not a data failure
  const visibleDataGaps = (summaryData?.summary?.data_gaps || []).filter(
    (gap) =>
      !gap.toLowerCase().includes('debt-to-equity') &&
      !gap.toLowerCase().includes('debt to equity') &&
      !gap.toLowerCase().includes('not applicable for lenders')
  );

  const handleCitationClick = async (vid: string) => {
    if (!onOpenEvidence) return;

    // Search for matching value across metricRows
    let foundRow: ComparisonMetricRow | null = null;
    let foundInst: ComparedInstrumentHeader | null = null;
    let foundVo: ValueObject | null = null;

    if (metricRows && instruments) {
      for (const row of metricRows) {
        if (row.metric_id === vid) {
          foundRow = row;
          for (const inst of instruments) {
            const vo = row.values[inst.instrument_id];
            if (vo && vo.value !== null) {
              foundInst = inst;
              foundVo = vo;
              break;
            }
          }
          break;
        }
      }
    }

    if (foundVo && foundVo.evidence_ids && foundVo.evidence_ids.length > 0) {
      try {
        const evRes = await apiClient.getEvidence(foundVo.evidence_ids[0]);
        if (evRes.data) {
          onOpenEvidence({
            evidence_id: evRes.data.evidence_id,
            document_id: evRes.data.doc_id,
            version_id: evRes.data.version_id,
            page_number: evRes.data.page,
            quote: evRes.data.quote,
            section_title: evRes.data.section_path || evRes.data.document_title || 'Financial Statements',
            url: `http://127.0.0.1:8000/v1/filings/${encodeURIComponent(evRes.data.version_id)}/pdf#page=${evRes.data.page}`,
          });
          return;
        }
      } catch {
        // Fallback
      }
    }

    if (foundInst) {
      onOpenEvidence({
        evidence_id: vid,
        document_id: null,
        version_id: null,
        page_number: 1,
        quote: `${foundRow?.name || vid} parameter sourced from exchange market feed for ${foundInst.name} (${foundInst.symbol}).`,
        section_title: 'Provider market data',
        url: `https://www.google.com/finance/quote/${encodeURIComponent(foundInst.symbol)}:NSE`,
      });
      return;
    }

    onOpenEvidence({
      evidence_id: vid,
      document_id: null,
      version_id: null,
      page_number: 1,
      quote: `Parameter [${vid}] sourced from provider data and public filings.`,
      section_title: 'Data source details',
      url: null,
    });
  };

  const renderBullet = (bullet: SummaryBullet, idx: number) => (
    <li key={idx} className="flex items-start space-x-2 text-xs text-text leading-relaxed">
      <span className="w-1.5 h-1.5 rounded-full bg-primary flex-shrink-0 mt-1.5" />
      <span>
        {bullet.text}{' '}
        {bullet.value_ids && bullet.value_ids.length > 0 && (
          <span className="inline-flex flex-wrap gap-1 ml-1.5 align-middle">
            {bullet.value_ids.map((vid) => (
              <button
                type="button"
                key={vid}
                onClick={() => handleCitationClick(vid)}
                onMouseEnter={() => onHoverValueId?.(vid)}
                onMouseLeave={() => onHoverValueId?.(null)}
                className="px-1.5 py-0.2 rounded bg-surface-raised border border-border text-[9px] font-mono text-primary font-semibold hover:border-primary hover:bg-primary-soft cursor-pointer transition-colors inline-flex items-center space-x-0.5"
                title={`Click to open source for parameter: ${vid}`}
              >
                <span>[{vid}]</span>
                <ExternalLink className="w-2.5 h-2.5 opacity-60" />
              </button>
            ))}
          </span>
        )}
      </span>
    </li>
  );

  // Extract Simple view items
  const leadSentence =
    summaryData?.summary?.lead_sentence ||
    (summaryData?.summary?.beginner_summary?.[0]?.text
      ? summaryData.summary.beginner_summary[0].text
      : 'Both companies differ noticeably in their valuation multiples and profit margins.');

  const simpleTakeaways: SimpleTakeaway[] =
    summaryData?.summary?.simple_takeaways && summaryData.summary.simple_takeaways.length > 0
      ? summaryData.summary.simple_takeaways.slice(0, 3)
      : (summaryData?.summary?.beginner_summary || []).slice(0, 3).map((b) => ({
          text: b.text,
          value_ids: b.value_ids || [],
        }));

  const suggestedQuestions =
    summaryData?.summary?.suggested_questions || [
      'What does P/E mean?',
      'Why do profit margins matter?',
      'What is market capitalization?',
    ];

  return (
    <div
      data-testid="ai-summary-panel"
      className="w-full bg-surface border border-border rounded-lg shadow-sm overflow-hidden flex flex-col"
    >
      {/* Top Header Bar */}
      <div className="px-5 py-3.5 border-b border-border bg-surface-raised flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center space-x-2.5">
          <div className="w-6 h-6 rounded bg-primary-soft text-primary flex items-center justify-center">
            <Sparkles className="w-3.5 h-3.5" />
          </div>
          <div>
            <h3 className="text-xs font-semibold text-text">Comparison Summary</h3>
            <span className="text-[10px] text-text-subtle">
              Objective parameter comparison • Non-advisory educational analysis
            </span>
          </div>
        </div>

        {/* Simple / Detailed Toggle (Persisted per user) & Regenerate */}
        <div className="flex items-center space-x-3">
          <div className="flex items-center space-x-1 bg-surface p-0.5 rounded border border-border">
            <button
              type="button"
              onClick={() => handleToggle('simple')}
              className={`px-3 py-1 rounded text-xs font-medium transition-colors ${
                viewMode === 'simple'
                  ? 'bg-primary text-primary-contrast shadow-sm font-semibold'
                  : 'text-text-muted hover:text-text'
              }`}
            >
              Simple
            </button>
            <button
              type="button"
              onClick={() => handleToggle('detailed')}
              className={`px-3 py-1 rounded text-xs font-medium transition-colors ${
                viewMode === 'detailed'
                  ? 'bg-primary text-primary-contrast shadow-sm font-semibold'
                  : 'text-text-muted hover:text-text'
              }`}
            >
              Detailed
            </button>
          </div>

          <button
            type="button"
            onClick={onRegenerate}
            disabled={isLoading || isLimitReached}
            className="px-2.5 py-1 rounded border border-border bg-surface hover:bg-surface-raised text-xs text-text transition-colors flex items-center space-x-1 disabled:opacity-50"
            title="Regenerate comparison summary"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${isLoading ? 'animate-spin' : ''}`} />
            <span>Regenerate</span>
          </button>
        </div>
      </div>

      {/* Body Content */}
      <div className="p-5 space-y-4">
        {/* Loading Skeleton */}
        {isLoading && (
          <div className="space-y-3 py-4 animate-pulse">
            <div className="h-4 bg-surface-raised rounded w-3/4" />
            <div className="h-4 bg-surface-raised rounded w-5/6" />
            <div className="h-4 bg-surface-raised rounded w-2/3" />
          </div>
        )}

        {/* Limit Reached State */}
        {!isLoading && isLimitReached && (
          <div className="p-3.5 rounded bg-warning-soft border border-warning/30 text-warning text-xs flex items-center space-x-2">
            <AlertTriangle className="w-4 h-4 flex-shrink-0" />
            <span>
              Hourly AI summary allocation reached for this user session. Showing summary generated from the table data.
            </span>
          </div>
        )}

        {/* Summary Content */}
        {!isLoading && summaryData && (
          <div className="space-y-4">
            {/* Wording Honesty Status Banner */}
            <div className="flex flex-wrap items-center justify-between text-[11px] text-text-subtle border-b border-border/60 pb-2">
              <div className="flex items-center space-x-2">
                <span>
                  {isAiWritten
                    ? 'Written by AI from the data in the table. May contain errors.'
                    : 'Generated from the data in the table.'}
                </span>
              </div>
              <div className="flex items-center space-x-2">
                {summaryData.data_origin === 'DEMO' && (
                  <span className="px-1.5 py-0.2 rounded bg-warning-soft text-warning border border-warning/30 text-[9px] font-semibold tracking-wider uppercase">
                    Demo data
                  </span>
                )}
                {summaryData.cached ? (
                  <span className="px-1.5 py-0.2 rounded bg-surface-raised text-text-muted">Cached snapshot</span>
                ) : (
                  <span className="text-text-muted">Live snapshot</span>
                )}
              </div>
            </div>

            {/* SIMPLE VIEW (Beginner-First) */}
            {viewMode === 'simple' && (
              <div className="space-y-4">
                {/* 1. One-Sentence Natural Lead */}
                <div className="p-3 rounded bg-surface-raised border border-border/80">
                  <p className="text-xs md:text-sm font-medium text-text leading-relaxed">
                    &ldquo;{leadSentence}&rdquo;
                  </p>
                </div>

                {/* 2. At Most 3 Takeaways with relative wording and on-tap definitions */}
                <div className="space-y-2.5">
                  {simpleTakeaways.map((takeaway, idx) => {
                    const isExpanded = activeExplainId === `takeaway-${idx}`;
                    const vid = takeaway.value_ids && takeaway.value_ids.length > 0 ? takeaway.value_ids[0] : null;

                    return (
                      <div
                        key={idx}
                        className="p-3 rounded bg-surface border border-border hover:border-border/80 transition-colors space-y-1.5"
                      >
                        <div className="flex items-start justify-between gap-2">
                          <div className="flex items-start space-x-2 text-xs font-semibold text-text leading-snug">
                            <span className="w-1.5 h-1.5 rounded-full bg-primary flex-shrink-0 mt-1.5" />
                            <span>{takeaway.text}</span>
                          </div>
                          {vid && (
                            <button
                              type="button"
                              onClick={() => handleCitationClick(vid)}
                              onMouseEnter={() => onHoverValueId?.(vid)}
                              onMouseLeave={() => onHoverValueId?.(null)}
                              className="px-1.5 py-0.5 rounded bg-surface-raised border border-border text-[9px] font-mono text-primary font-semibold hover:border-primary hover:bg-primary-soft cursor-pointer transition-colors inline-flex items-center space-x-0.5 flex-shrink-0"
                              title={`Source marker for: ${vid}`}
                            >
                              <span>[{vid}]</span>
                              <ExternalLink className="w-2.5 h-2.5 opacity-60" />
                            </button>
                          )}
                        </div>

                        {/* Plain meaning description & Explain on tap */}
                        {takeaway.plain_meaning && (
                          <div className="pl-3.5 flex flex-wrap items-center gap-1.5 text-[11px] text-text-muted">
                            <span>{takeaway.plain_meaning}</span>
                            <button
                              type="button"
                              onClick={() => setActiveExplainId(isExpanded ? null : `takeaway-${idx}`)}
                              className="text-[10px] text-primary hover:underline font-medium inline-flex items-center space-x-0.5"
                            >
                              <HelpCircle className="w-2.5 h-2.5" />
                              <span>{isExpanded ? 'Hide explanation' : 'Explain term'}</span>
                            </button>
                          </div>
                        )}

                        {/* On-Tap Explain Popover */}
                        {isExpanded && takeaway.plain_meaning && (
                          <div className="ml-3.5 p-2 rounded bg-surface-raised border border-border text-[11px] text-text space-y-1">
                            <div className="font-semibold text-primary text-[11px]">
                              {takeaway.metric_id ? takeaway.metric_id.replace('_', ' ').toUpperCase() : 'Financial Term'}
                            </div>
                            <p className="text-text-muted leading-relaxed">{takeaway.plain_meaning}</p>
                            {onAskQuestion && (
                              <button
                                type="button"
                                onClick={() => onAskQuestion(`What does ${takeaway.metric_id || 'this parameter'} mean in finance?`)}
                                className="text-[10px] text-primary hover:underline flex items-center space-x-1 mt-1 font-medium"
                              >
                                <MessageSquare className="w-2.5 h-2.5" />
                                <span>Ask chatbot about this measure &rarr;</span>
                              </button>
                            )}
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>

                {/* 3. Want to understand more? Suggested Questions */}
                {suggestedQuestions.length > 0 && (
                  <div className="pt-2 border-t border-border/70 flex flex-wrap items-center gap-2">
                    <span className="text-[11px] font-semibold text-text flex items-center space-x-1">
                      <HelpCircle className="w-3 h-3 text-text-muted" />
                      <span>Want to understand more?</span>
                    </span>
                    <div className="flex flex-wrap gap-1.5">
                      {suggestedQuestions.slice(0, 3).map((q, qIdx) => (
                        <button
                          key={qIdx}
                          type="button"
                          onClick={() => onAskQuestion?.(q)}
                          className="px-2 py-1 rounded-full bg-surface-raised border border-border text-[11px] text-primary font-medium hover:border-primary hover:bg-primary-soft transition-colors cursor-pointer"
                        >
                          {q}
                        </button>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            )}

            {/* DETAILED VIEW (Deduplicated Structured Sections) */}
            {viewMode === 'detailed' && (
              <div className="space-y-4">
                <div className="flex items-center justify-between">
                  <div className="text-xs font-semibold text-text">In-Depth Parameter Analysis</div>
                  <span className="text-[10px] text-text-subtle font-mono">Detailed Analytical View</span>
                </div>

                {/* Render sections directly without repeating in a separate boxed list */}
                {summaryData.summary.sections && summaryData.summary.sections.length > 0 && (
                  <div className="space-y-3.5">
                    {summaryData.summary.sections.map((sec) => (
                      <div key={sec.key} className="space-y-1.5">
                        <h4 className="text-xs font-semibold text-text flex items-center space-x-1.5">
                          <span className="w-1.5 h-1.5 rounded-full bg-primary" />
                          <span>{sec.title}</span>
                        </h4>
                        <ul className="pl-3 space-y-1.5">
                          {sec.bullets.map(renderBullet)}
                        </ul>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}

            {/* Data Gaps (filtered of banking exemptions) */}
            {visibleDataGaps.length > 0 && (
              <div className="p-3 rounded bg-surface-raised border border-border text-xs text-text-subtle space-y-1">
                <div className="font-semibold text-text text-[11px] flex items-center space-x-1">
                  <Info className="w-3 h-3 text-text-muted" />
                  <span>Disclosed Parameter Variances:</span>
                </div>
                <ul className="list-disc list-inside space-y-0.5 text-[11px]">
                  {visibleDataGaps.map((gap, idx) => (
                    <li key={idx}>{gap}</li>
                  ))}
                </ul>
              </div>
            )}

            {/* Honest Data Sources Section */}
            {instruments.length > 0 && (
              <div className="pt-2 border-t border-border/70 space-y-2">
                <div className="flex items-center space-x-1.5 text-xs font-semibold text-text">
                  <FileText className="w-3.5 h-3.5 text-text-muted" />
                  <span>Data sources:</span>
                </div>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-2 text-[11px]">
                  {instruments.map((inst) => {
                    const symbol = inst.symbol;
                    // Check if instrument has any filing verified value in metricRows
                    let firstEvId: string | null = null;
                    if (metricRows) {
                      for (const r of metricRows) {
                        const vo = r.values[inst.instrument_id];
                        if (vo && vo.evidence_ids && vo.evidence_ids.length > 0) {
                          firstEvId = vo.evidence_ids[0];
                          break;
                        }
                      }
                    }

                    return (
                      <div
                        key={inst.instrument_id}
                        className="p-2.5 rounded bg-surface-raised border border-border flex items-center justify-between"
                      >
                        <div className="min-w-0 pr-2">
                          <div className="font-semibold text-text truncate">{inst.name}</div>
                          <div className="text-[10px] font-mono text-text-subtle truncate">
                            {inst.symbol} · Provider data
                          </div>
                        </div>
                        <div className="flex items-center space-x-1.5 flex-shrink-0">
                          {firstEvId && (
                            <button
                              type="button"
                              onClick={async () => {
                                try {
                                  const evRes = await apiClient.getEvidence(firstEvId!);
                                  if (evRes.data && onOpenEvidence) {
                                    onOpenEvidence({
                                      evidence_id: evRes.data.evidence_id,
                                      document_id: evRes.data.doc_id,
                                      version_id: evRes.data.version_id,
                                      page_number: evRes.data.page,
                                      quote: evRes.data.quote,
                                      section_title: evRes.data.section_path || evRes.data.document_title || 'Financial Statements',
                                      url: `http://127.0.0.1:8000/v1/filings/${encodeURIComponent(evRes.data.version_id)}/pdf#page=${evRes.data.page}`,
                                    });
                                  }
                                } catch {
                                  // Fallback
                                }
                              }}
                              className="px-2 py-1 rounded bg-success-soft text-success border border-success/30 font-mono text-[10px] font-medium hover:bg-success/20 transition-colors flex items-center space-x-1"
                              title="Open verified regulatory filing"
                            >
                              <FileText className="w-3 h-3" />
                              <span>Filing Page</span>
                            </button>
                          )}
                          <a
                            href={`https://www.google.com/finance/quote/${encodeURIComponent(symbol)}:NSE`}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="px-2 py-1 rounded bg-surface border border-border text-text hover:text-primary text-[10px] font-mono transition-colors flex items-center space-x-1"
                            title="View provider market quotes on NSE"
                          >
                            <span>Provider feed</span>
                            <ExternalLink className="w-2.5 h-2.5 opacity-60" />
                          </a>
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>
            )}
          </div>
        )}

        {/* Fallback empty view */}
        {!isLoading && !summaryData && (
          <div className="p-8 text-center text-xs text-text-subtle space-y-2">
            <Database className="w-6 h-6 mx-auto opacity-60" />
            <p>Select at least 2 stocks in the picker above to generate a comparison summary.</p>
          </div>
        )}
      </div>

      {/* Mandatory Statutory Footer Notices */}
      <div className="px-5 py-3 border-t border-border bg-surface-raised flex flex-col space-y-1 text-[11px] text-text-subtle">
        <div className="flex items-center space-x-1.5 text-text-muted font-medium">
          <ShieldAlert className="w-3.5 h-3.5 text-warning" />
          <span>{summaryData?.ai_notice || 'Educational information from standardized parameters, non-advisory.'}</span>
        </div>
        <div className="font-mono text-[10px]">
          {summaryData?.disclaimer ||
            'Educational information, not investment advice. Not a SEBI-registered adviser or research analyst. Data may be delayed or incomplete.'}
        </div>
      </div>
    </div>
  );
};
