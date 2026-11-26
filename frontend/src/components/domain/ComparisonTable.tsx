import React, { useState } from 'react';
import {
  ChevronDown,
  ChevronRight,
  HelpCircle,
  ShieldCheck,
  AlertCircle,
  FileText,
  Info,
  MessageCircle,
} from 'lucide-react';
import {
  apiClient,
  ComparisonMetricRow,
  ComparedInstrumentHeader,
  ValueObject,
  ChatCitation,
} from '../../api/client';
import { provenanceInfo } from './ValueSourcePopover';

interface ComparisonTableProps {
  instruments: ComparedInstrumentHeader[];
  metricRows: ComparisonMetricRow[];
  tier: 'BEGINNER' | 'EXPERT';
  highlightedMetricId?: string | null;
  onOpenEvidence?: (citation: ChatCitation) => void;
}

const FilingEvidenceBadge: React.FC<{
  evidenceId: string;
  title: string;
  onOpenEvidence?: (citation: ChatCitation) => void;
}> = ({ evidenceId, title, onOpenEvidence }) => {
  const [unavailable, setUnavailable] = useState(false);
  if (unavailable) {
    return (
      <span
        data-testid="provenance-badge"
        title="The cited filing evidence could not be loaded, so this value is not shown as verified."
        className="inline-flex items-center px-1.5 py-0.5 rounded bg-surface-raised border border-border text-text-muted text-[13px] font-mono"
      >
        Evidence unavailable
      </span>
    );
  }
  return (
    <button
      type="button"
      data-testid="provenance-badge"
      title={`${title} Opens the cited filing passage in the app.`}
      onClick={async () => {
        try {
          const evRes = await apiClient.getEvidence(evidenceId);
          if (evRes.data && onOpenEvidence) {
            onOpenEvidence({
              evidence_id: evRes.data.evidence_id,
              document_id: evRes.data.doc_id,
              version_id: evRes.data.version_id,
              page_number: evRes.data.page,
              quote: evRes.data.quote,
              section_title: evRes.data.section_path || evRes.data.document_title || 'Filing',
              url: null,
            });
            return;
          }
        } catch {
          // fall through
        }
        setUnavailable(true);
      }}
      className="inline-flex items-center space-x-1 px-1.5 py-0.5 rounded bg-success-soft text-success text-[13px] font-mono hover:bg-success/20 transition-colors cursor-pointer"
    >
      <ShieldCheck className="w-3 h-3" />
      <span>Verified from filing</span>
      <FileText className="w-2.5 h-2.5 opacity-80" />
    </button>
  );
};

const NOT_YET_GROUP = 'Not available yet';

/** True when no selected stock has a value and the reason is that no source is connected. */
const isNotYetSourced = (r: ComparisonMetricRow) => {
  const vals = Object.values(r.values || {});
  return (
    vals.length > 0 &&
    vals.every((v) => (v?.value === null || v?.value === undefined) && (v?.quality_flags || []).includes('NOT_YET_SOURCED'))
  );
};

export const ComparisonTable: React.FC<ComparisonTableProps> = ({
  instruments,
  metricRows,
  tier,
  highlightedMetricId,
  onOpenEvidence,
}) => {
  // Collapsed categories state (the "Not available yet" group starts collapsed)
  const [collapsedCategories, setCollapsedCategories] = useState<Record<string, boolean>>({
    [NOT_YET_GROUP]: true,
  });
  // Expanded row explanation
  const [activeExplanation, setActiveExplanation] = useState<string | null>(null);

  // Group metric rows by category. Rows with no verified source for any stock go into
  // one collapsed "Not available yet" group at the bottom, so the table leads with real data.
  const groupOf = (r: ComparisonMetricRow) => (isNotYetSourced(r) ? NOT_YET_GROUP : r.category);
  const categories = [
    ...Array.from(new Set(metricRows.filter((r) => !isNotYetSourced(r)).map((r) => r.category))),
    ...(metricRows.some(isNotYetSourced) ? [NOT_YET_GROUP] : []),
  ];

  const toggleCategory = (cat: string) => {
    setCollapsedCategories((prev) => ({ ...prev, [cat]: !prev[cat] }));
  };

  const isAllCollapsed = categories.length > 0 && categories.every((cat) => collapsedCategories[cat]);

  const toggleExpandAll = () => {
    if (isAllCollapsed) {
      setCollapsedCategories({});
    } else {
      const all: Record<string, boolean> = {};
      categories.forEach((c) => {
        all[c] = true;
      });
      setCollapsedCategories(all);
    }
  };

  const formatValue = (val: any, unit: string) => {
    if (val === null || val === undefined || val === '') return '—';
    const num = typeof val === 'number' ? val : parseFloat(String(val));
    if (isNaN(num)) return String(val);
    if (unit === '₹ Cr' || unit === 'INR Cr') {
      return `₹${num.toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })} Cr`;
    }
    if (unit === '%') {
      return `${num.toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}%`;
    }
    if (unit === 'x' || unit === 'Ratio') {
      return `${num.toFixed(2)}x`;
    }
    return num.toLocaleString('en-IN');
  };

  const getProvenanceBadge = (vo: ValueObject, metricName: string, inst?: ComparedInstrumentHeader) => {
    const info = provenanceInfo(vo.provenance_class, vo.quality_flags);
    const title = `${metricName}${inst ? ` (${inst.symbol})` : ''}. Source: ${vo.source_name || 'not recorded'}.${
      info.note ? ` ${info.note}` : ''
    }`;
    if (vo.provenance_class === 'FILING_VERIFIED' && vo.evidence_ids && vo.evidence_ids.length > 0) {
      return <FilingEvidenceBadge evidenceId={vo.evidence_ids[0]} title={title} onOpenEvidence={onOpenEvidence} />;
    }
    return (
      <span
        data-testid="provenance-badge"
        title={title}
        className="inline-flex items-center px-1.5 py-0.5 rounded bg-surface-raised border border-border text-text-muted text-[13px] font-mono"
      >
        {info.label}
      </span>
    );
  };

  return (
    <div className="w-full bg-surface border border-border rounded-lg shadow-sm overflow-hidden flex flex-col">
      <div className="overflow-x-auto">
        <table className="w-full border-collapse text-left text-xs" data-testid="comparison-table">
          {/* Table Header */}
          <thead>
            <tr className="bg-surface-raised border-b border-border">
              {/* Sticky First Column */}
              <th className="sticky left-0 z-20 bg-surface-raised px-4 py-3 min-w-[240px] max-w-[280px] font-semibold text-text border-r border-border">
                <div className="flex items-center justify-between">
                  <span>Parameter ({tier === 'BEGINNER' ? 'Beginner View' : 'Expert View'})</span>
                  <button
                    type="button"
                    onClick={toggleExpandAll}
                    className="px-2 py-0.5 rounded text-[13px] font-mono text-text-muted hover:text-text bg-surface border border-border transition-colors"
                    title={isAllCollapsed ? 'Expand all categories' : 'Collapse all categories'}
                  >
                    {isAllCollapsed ? 'Expand All' : 'Collapse All'}
                  </button>
                </div>
              </th>

              {/* Instrument Headers */}
              {instruments.map((inst) => {
                const cov = inst.metric_coverage_pct ?? (inst as any).coverage_pct;
                return (
                  <th
                    key={inst.instrument_id}
                    className="px-4 py-3 min-w-[200px] text-right font-normal border-r border-border/60 last:border-r-0"
                  >
                    <div className="flex flex-col items-end space-y-0.5">
                      <span className="font-semibold text-text text-xs">{inst.symbol}</span>
                      <span className="text-[13px] text-text-muted truncate max-w-[180px]">{inst.name}</span>
                      <div className="flex items-center space-x-1.5 mt-1">
                        <span className="px-1.5 py-0.2 rounded text-[13px] font-mono bg-surface border border-border text-text-subtle">
                          {inst.size_bucket}
                        </span>
                        {cov !== undefined && cov !== null && (
                          <span className="text-[13px] font-mono text-text-subtle">
                            {Number(cov).toFixed(0)}% cov
                          </span>
                        )}
                      </div>
                    </div>
                  </th>
                );
              })}
            </tr>
          </thead>

          {/* Table Body Grouped by Category */}
          <tbody className="divide-y divide-border/60">
            {categories.map((category) => {
              const rowsInCategory = metricRows.filter((r) => groupOf(r) === category);
              const isCollapsed = collapsedCategories[category];

              return (
                <React.Fragment key={category}>
                  {/* Category Section Header Row */}
                  <tr
                    onClick={() => toggleCategory(category)}
                    data-testid={category === NOT_YET_GROUP ? 'not-yet-group' : undefined}
                    className="bg-surface border-y border-border cursor-pointer hover:bg-surface-raised transition-colors"
                  >
                    <td
                      colSpan={instruments.length + 1}
                      className="px-4 py-2 text-xs font-semibold text-text"
                    >
                      <div className="flex items-center space-x-2">
                        {isCollapsed ? (
                          <ChevronRight className="w-3.5 h-3.5 text-text-subtle" />
                        ) : (
                          <ChevronDown className="w-3.5 h-3.5 text-text-subtle" />
                        )}
                        <span className="uppercase tracking-wider font-mono text-[13px] text-text-muted">
                          {category}
                        </span>
                        <span className="text-[13px] font-mono text-text-subtle">
                          ({rowsInCategory.length} metrics)
                        </span>
                        {category === NOT_YET_GROUP && (
                          <span className="text-[13px] font-normal text-text-subtle normal-case">
                            No verified source yet. These will come from the companies&apos; annual reports.
                          </span>
                        )}
                      </div>
                    </td>
                  </tr>

                  {/* Metrics in Category */}
                  {!isCollapsed &&
                    rowsInCategory.map((row) => {
                      const isHighlighted = highlightedMetricId === row.metric_id;
                      const isExplanationOpen = activeExplanation === row.metric_id;
                      const rowName =
                        (tier === 'EXPERT' ? row.expert_label : row.plain_label) || row.name || row.metric_id;

                      return (
                        <React.Fragment key={row.metric_id}>
                          <tr
                            id={`row-${row.metric_id}`}
                            className={`transition-colors ${
                              isHighlighted
                                ? 'bg-primary-soft/40 ring-1 ring-primary/40'
                                : 'hover:bg-surface-raised/60'
                            }`}
                          >
                            {/* Sticky Metric Name Column */}
                            <td className="sticky left-0 z-10 bg-surface px-4 py-3 border-r border-border min-w-[240px] max-w-[280px]">
                              <div className="flex items-start justify-between space-x-2">
                                <div>
                                  <div className="font-medium text-text">{rowName}</div>
                                  <div className="text-[13px] text-text-subtle font-mono">{row.unit}</div>
                                </div>
                                <button
                                  type="button"
                                  onClick={() => setActiveExplanation(isExplanationOpen ? null : row.metric_id)}
                                  className="text-text-subtle hover:text-primary transition-colors p-0.5"
                                  title="Learn about this parameter"
                                  aria-label={`Explain ${rowName}`}
                                >
                                  <HelpCircle className="w-3.5 h-3.5" />
                                </button>
                              </div>
                            </td>

                            {/* Instrument Value Cells */}
                            {instruments.map((inst) => {
                              const vo = row.values[inst.instrument_id];
                              const isLeader = row.leader && row.leader.instrument_id === inst.instrument_id;

                              return (
                                <td
                                  key={inst.instrument_id}
                                  className="px-4 py-3 text-right border-r border-border/40 last:border-r-0 align-top"
                                >
                                  {!vo || vo.value === null ? (
                                    <div className="text-text-subtle text-[13px] font-mono italic text-right max-w-[160px] ml-auto">
                                      {vo?.reason ? (
                                        vo.reason.startsWith('Not applicable for lenders') ? (
                                          <span title={vo.reason} className="cursor-help text-text-muted not-italic font-normal">
                                            Not applicable for lenders
                                          </span>
                                        ) : (
                                          vo.reason
                                        )
                                      ) : (
                                        'Data unavailable'
                                      )}
                                    </div>
                                  ) : vo.quality_flags && vo.quality_flags.includes('DATA_SUSPECT' as any) ? (
                                    <div className="flex flex-col items-end space-y-1">
                                      <span
                                        title={vo.reason || 'Data value is outside plausible bounds'}
                                        className="px-1.5 py-0.5 rounded text-[13px] font-mono bg-warning-soft text-warning border border-warning/30 flex items-center space-x-1 cursor-help"
                                      >
                                        <AlertCircle className="w-3 h-3" />
                                        <span>Check data</span>
                                      </span>
                                      <div className="mt-0.5">{getProvenanceBadge(vo, rowName, inst)}</div>
                                    </div>
                                  ) : (
                                    <div className="flex flex-col items-end space-y-1">
                                      {/* Value & Tabular Number */}
                                      <div className="flex items-center space-x-1.5">
                                        {/* Directional Leader Tag (favourable metrics only, never neutral) */}
                                        {isLeader && (
                                          <span
                                            title={row.leader?.note || 'generally considered stronger on this measure'}
                                            className="px-1.5 py-0.2 rounded text-[13px] font-mono uppercase bg-primary-soft text-primary font-semibold border border-primary/20"
                                          >
                                            {row.leader?.label}
                                          </span>
                                        )}
                                        <span className="font-mono text-xs font-semibold text-text">
                                          {formatValue(vo.value, row.unit)}
                                        </span>
                                      </div>

                                      {/* Period & Basis */}
                                      {(vo.period || vo.basis) && (
                                        <span className="text-[13px] font-mono text-text-subtle">
                                          {[vo.period, vo.basis].filter(Boolean).join(' · ')}
                                        </span>
                                      )}

                                      {/* Provenance Badge */}
                                      <div className="mt-0.5">{getProvenanceBadge(vo, rowName, inst)}</div>

                                      {/* Quality Flags with tooltips */}
                                      {vo.quality_flags && vo.quality_flags.length > 0 && (
                                        <div className="flex items-center space-x-1 mt-0.5">
                                          {vo.quality_flags.map((flag) => (
                                            <span
                                              key={flag}
                                              title={`Data Quality Flag: ${flag}`}
                                              className="px-1 py-0.2 rounded text-[13px] font-mono bg-warning-soft text-warning border border-warning/30 flex items-center space-x-0.5"
                                            >
                                              <AlertCircle className="w-2.5 h-2.5" />
                                              <span>{flag}</span>
                                            </span>
                                          ))}
                                        </div>
                                      )}
                                    </div>
                                  )}
                                </td>
                              );
                            })}
                          </tr>

                          {/* Expandable Explanation Drawer */}
                          {isExplanationOpen && (
                            <tr className="bg-surface-raised/90 border-b border-border/80">
                              <td colSpan={instruments.length + 1} className="px-5 py-3">
                                <div className="text-xs text-text-muted leading-relaxed space-y-1 max-w-3xl">
                                  <div className="flex items-center space-x-1.5 font-semibold text-text text-xs">
                                    <Info className="w-3.5 h-3.5 text-primary" />
                                    <span>Explanation: {rowName}</span>
                                  </div>
                                  <p>{row.explanation}</p>
                                  {tier === 'EXPERT' && row.expert_note && (
                                    <p className="text-text-subtle italic text-[13px] mt-1">
                                      Expert note: {row.expert_note}
                                    </p>
                                  )}
                                  <div className="pt-1.5 flex items-center space-x-3">
                                    <a
                                      href={`/terms?term=${encodeURIComponent(rowName)}&metric_id=${encodeURIComponent(row.metric_id)}${instruments.length > 0 ? `&ticker=${encodeURIComponent(instruments[0].symbol)}` : ''}`}
                                      className="inline-flex items-center space-x-1 text-[13px] font-semibold text-primary hover:underline font-mono"
                                      title="Open interactive explanation and worked example in chat"
                                    >
                                      <MessageCircle className="w-3 h-3" />
                                      <span>Explain in Chat &rarr;</span>
                                    </a>
                                  </div>
                                </div>
                              </td>
                            </tr>
                          )}
                        </React.Fragment>
                      );
                    })}
                </React.Fragment>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
};
