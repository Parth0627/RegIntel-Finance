import React, { useEffect, useId, useLayoutEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { FileText, X } from 'lucide-react';
import { apiClient, ChatCitation, SummaryValueRef } from '../../api/client';

/**
 * In-app explanation of a summary marker such as [v11].
 * Shows only stored details of the value (never a generated or external link).
 * "Open in filing" appears only for filing-verified values whose evidence record loads,
 * and opens the app's own evidence viewer.
 */

export const provenanceInfo = (
  provenance: string,
  qualityFlags: string[] = []
): { label: string; note: string | null } => {
  if (qualityFlags.includes('NOT_YET_SOURCED')) {
    return { label: 'Not available yet', note: 'No verified source is connected for this yet.' };
  }
  if (qualityFlags.includes('ILLUSTRATIVE') || provenance === 'SYNTHETIC') {
    return { label: 'Illustrative', note: 'Placeholder, not real data.' };
  }
  switch (provenance) {
    case 'FILING_VERIFIED':
      return { label: 'Verified from filing', note: null };
    case 'PROVIDER_REPORTED':
      return { label: 'Provider data', note: 'Provider data, not independently verified.' };
    case 'DERIVED':
      return { label: 'Derived', note: 'Calculated in the app from stored data.' };
    case 'CSV_IMPORTED':
      return { label: 'Imported', note: 'Imported file, not independently verified.' };
    default:
      return { label: 'Unknown source', note: 'Source not recorded.' };
  }
};

const formatDate = (iso: string | null): string | null => {
  if (!iso) return null;
  return String(iso).slice(0, 10);
};

interface ValueMarkerProps {
  valueId: string;
  valueRef?: SummaryValueRef;
  onHoverValueId?: (metricId: string | null) => void;
  onOpenEvidence?: (citation: ChatCitation) => void;
}

export const ValueMarker: React.FC<ValueMarkerProps> = ({ valueId, valueRef, onHoverValueId, onOpenEvidence }) => {
  const [open, setOpen] = useState(false);
  const [evidence, setEvidence] = useState<ChatCitation | null>(null);
  const buttonRef = useRef<HTMLButtonElement>(null);
  const dialogRef = useRef<HTMLDivElement>(null);
  const dialogId = useId();

  // Load filing evidence only for filing-verified values; the button appears only if it loads.
  useEffect(() => {
    setEvidence(null);
    if (!open || !valueRef || valueRef.provenance_class !== 'FILING_VERIFIED' || !valueRef.evidence_ids?.length) return;
    let cancelled = false;
    apiClient
      .getEvidence(valueRef.evidence_ids[0])
      .then((res) => {
        if (cancelled || !res.data) return;
        setEvidence({
          evidence_id: res.data.evidence_id,
          document_id: res.data.doc_id,
          version_id: res.data.version_id,
          page_number: res.data.page,
          quote: res.data.quote,
          section_title: res.data.section_path || res.data.document_title || 'Filing',
          url: null,
        });
      })
      .catch(() => undefined);
    return () => {
      cancelled = true;
    };
  }, [open, valueRef]);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        setOpen(false);
        buttonRef.current?.focus();
      }
    };
    const onClickAway = (e: MouseEvent) => {
      const t = e.target as Node;
      if (!dialogRef.current?.contains(t) && !buttonRef.current?.contains(t)) setOpen(false);
    };
    document.addEventListener('keydown', onKey);
    document.addEventListener('mousedown', onClickAway);
    return () => {
      document.removeEventListener('keydown', onKey);
      document.removeEventListener('mousedown', onClickAway);
    };
  }, [open]);

  // The popover is drawn in a top-level layer (so no card clips it), next to its marker and
  // kept inside the viewport: shifted left near the right edge, opened upward when needed.
  const [pos, setPos] = useState<{ left: number; top: number } | null>(null);
  useLayoutEffect(() => {
    if (!open) {
      setPos(null);
      return;
    }
    const place = () => {
      const btn = buttonRef.current;
      const dlg = dialogRef.current;
      if (!btn) return;
      const r = btn.getBoundingClientRect();
      const w = dlg?.offsetWidth ?? 288;
      const h = dlg?.offsetHeight ?? 220;
      const margin = 12;
      const left = Math.min(Math.max(margin, r.left), window.innerWidth - w - margin);
      const below = r.bottom + 6;
      const top = below + h > window.innerHeight - margin ? Math.max(margin, r.top - h - 6) : below;
      setPos({ left, top });
    };
    place();
    const raf = requestAnimationFrame(place);
    window.addEventListener('resize', place);
    window.addEventListener('scroll', place, true);
    return () => {
      cancelAnimationFrame(raf);
      window.removeEventListener('resize', place);
      window.removeEventListener('scroll', place, true);
    };
  }, [open, evidence]);

  const hoverTarget = valueRef?.metric_id ?? null;

  if (!valueRef) {
    // No stored details for this marker: show it as plain text, not as a control.
    return (
      <span
        data-testid={`marker-${valueId}`}
        className="px-1.5 rounded bg-surface-raised border border-border text-[13px] font-mono text-text-subtle"
        title="Source details are not available for this marker."
      >
        [{valueId}]
      </span>
    );
  }

  const prov = provenanceInfo(valueRef.provenance_class, valueRef.quality_flags);
  const asOf = formatDate(valueRef.as_of);

  return (
    <span className="relative inline-block">
      <button
        ref={buttonRef}
        type="button"
        data-testid={`marker-${valueId}`}
        aria-haspopup="dialog"
        aria-expanded={open}
        aria-controls={open ? dialogId : undefined}
        aria-label={`Source details for ${valueRef.metric_name}, ${valueRef.company}`}
        onClick={() => setOpen((o) => !o)}
        onFocus={() => onHoverValueId?.(hoverTarget)}
        onBlur={() => onHoverValueId?.(null)}
        onMouseEnter={() => onHoverValueId?.(hoverTarget)}
        onMouseLeave={() => onHoverValueId?.(null)}
        className="px-1.5 rounded bg-surface-raised border border-border text-[13px] font-mono text-primary font-semibold hover:border-primary hover:bg-primary-soft cursor-pointer transition-colors"
      >
        [{valueId}]
      </button>
      {open && createPortal(
        <div
          ref={dialogRef}
          id={dialogId}
          role="dialog"
          aria-label={`${valueRef.metric_name} for ${valueRef.company}`}
          data-testid="value-popover"
          data-value-id={valueId}
          style={{ left: pos?.left ?? -9999, top: pos?.top ?? -9999 }}
          className="fixed z-[60] w-72 max-w-[calc(100vw-24px)] rounded-panel border border-border bg-surface-raised shadow-lg p-4 text-[13px] text-text space-y-1.5 text-left normal-case font-sans"
        >
          <div className="flex items-start justify-between gap-2">
            <div className="font-semibold text-text" data-testid="popover-metric">
              {valueRef.metric_name}
            </div>
            <button
              type="button"
              aria-label="Close source details"
              onClick={() => {
                setOpen(false);
                buttonRef.current?.focus();
              }}
              className="text-text-muted hover:text-text"
            >
              <X className="w-3.5 h-3.5" />
            </button>
          </div>
          <div className="text-base font-mono font-semibold" data-testid="popover-value">
            {valueRef.display_value}
          </div>
          <dl className="grid grid-cols-[80px_1fr] gap-x-2 gap-y-0.5 text-text-muted">
            <dt>Company</dt>
            <dd className="text-text" data-testid="popover-company">{valueRef.company}</dd>
            {valueRef.period && (
              <>
                <dt>Period</dt>
                <dd className="text-text" data-testid="popover-period">{valueRef.period}</dd>
              </>
            )}
            <dt>As of</dt>
            <dd className="text-text" data-testid="popover-asof">{asOf ?? 'Not recorded'}</dd>
            <dt>Source</dt>
            <dd className="text-text" data-testid="popover-source">{valueRef.source_name || 'Not recorded'}</dd>
          </dl>
          <div className="flex items-center gap-2 pt-1">
            <span
              data-testid="popover-provenance"
              className="px-1.5 py-0.5 rounded border border-border bg-surface-raised font-mono text-[13px]"
            >
              {prov.label}
            </span>
            {prov.note && <span className="text-text-muted" data-testid="popover-note">{prov.note}</span>}
          </div>
          {valueRef.reason && <div className="text-text-subtle">{valueRef.reason}</div>}
          {evidence && onOpenEvidence && (
            <button
              type="button"
              data-testid="popover-open-filing"
              onClick={() => {
                onOpenEvidence(evidence);
                setOpen(false);
              }}
              className="mt-1 inline-flex items-center gap-1 px-2 py-1 rounded bg-primary text-primary-contrast font-medium hover:bg-primary-hover"
            >
              <FileText className="w-3 h-3" />
              <span>Open in filing</span>
            </button>
          )}
        </div>,
        document.body,
      )}
    </span>
  );
};
