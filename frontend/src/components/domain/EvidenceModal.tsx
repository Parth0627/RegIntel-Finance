import React, { useEffect, useState } from 'react';
import { X, FileText, CheckCircle2 } from 'lucide-react';
import { ChatCitation } from '../../api/client';

interface EvidenceModalProps {
  isOpen: boolean;
  onClose: () => void;
  citation: ChatCitation | null;
}

/** The app's own filing PDF route (relative, so it works behind the Vite proxy or nginx). */
const filingPdfPath = (citation: ChatCitation | null): string | null =>
  citation?.version_id ? `/v1/filings/${encodeURIComponent(citation.version_id)}/pdf` : null;

export const EvidenceModal: React.FC<EvidenceModalProps> = ({
  isOpen,
  onClose,
  citation,
}) => {
  // Offer the source PDF only when the app actually has it (no dead links)
  const [pdfAvailable, setPdfAvailable] = useState(false);
  const pdfPath = filingPdfPath(citation);
  useEffect(() => {
    setPdfAvailable(false);
    if (!isOpen || !pdfPath) return;
    let cancelled = false;
    fetch(pdfPath, { method: 'HEAD' })
      .then((res) => {
        if (!cancelled) setPdfAvailable(res.ok);
      })
      .catch(() => undefined);
    return () => {
      cancelled = true;
    };
  }, [isOpen, pdfPath]);

  if (!isOpen || !citation) return null;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="evidence-modal-title"
      className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-sm animate-fade-in"
    >
      <div className="bg-surface border border-border rounded-lg shadow-xl max-w-xl w-full overflow-hidden flex flex-col">
        {/* Header */}
        <div className="px-5 py-4 border-b border-border flex items-center justify-between bg-surface-raised">
          <div className="flex items-center space-x-2">
            <CheckCircle2 className="w-4 h-4 text-success" />
            <h3 id="evidence-modal-title" className="text-sm font-semibold text-text">
              Verified Filing Evidence (SEBI Offer Document)
            </h3>
          </div>
          <button
            onClick={onClose}
            aria-label="Close evidence modal"
            className="p-1 rounded text-text-muted hover:text-text hover:bg-surface transition-colors"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Content */}
        <div className="p-5 space-y-4 text-xs">
          {/* Metadata Row */}
          <div className="flex flex-wrap items-center gap-2">
            <span className="px-2.5 py-1 rounded bg-primary-soft text-primary font-mono text-[11px] font-semibold flex items-center space-x-1">
              <FileText className="w-3 h-3" />
              <span>Page {citation.page_number}</span>
            </span>
            {citation.section_title && (
              <span className="px-2.5 py-1 rounded bg-surface-raised border border-border text-text font-medium text-[11px]">
                {citation.section_title}
              </span>
            )}
            <span className="px-2 py-0.5 rounded bg-success-soft text-success text-[10px] font-mono font-medium">
              FILING_VERIFIED
            </span>
          </div>

          {/* Verbatim Quote */}
          <div>
            <div className="text-[11px] uppercase tracking-wider text-text-subtle font-mono mb-1.5">
              Verbatim Disclosure Span
            </div>
            <blockquote className="p-3.5 rounded bg-surface-raised border border-border text-text leading-relaxed font-mono text-xs italic">
              &ldquo;{citation.quote}&rdquo;
            </blockquote>
          </div>

          {/* Embedded Document Page Scan Preview */}
          {citation.evidence_id && (
            <div className="border border-border rounded overflow-hidden bg-surface-raised/30">
              <div className="px-3 py-1.5 bg-surface-raised border-b border-border text-[10px] font-mono text-text-subtle flex items-center justify-between">
                <span className="font-semibold text-text">SEBI Regulatory Document Page Scan</span>
                <span className="text-primary font-bold">Page {citation.page_number}</span>
              </div>
              <div className="p-2 max-h-64 overflow-y-auto flex justify-center bg-black/5 dark:bg-black/20">
                <img
                  src={`/v1/evidence/${encodeURIComponent(citation.evidence_id)}/page-image`}
                  alt={`Filing page ${citation.page_number} scan`}
                  className="rounded border border-border shadow-xs max-w-full object-contain"
                  onError={(e) => {
                    const parent = (e.target as HTMLElement).parentElement?.parentElement;
                    if (parent) parent.style.display = 'none';
                  }}
                />
              </div>
            </div>
          )}

          {/* Evidence ID & Verification Note */}
          <div className="text-[11px] text-text-subtle space-y-1">
            <div>Evidence ID: <span className="font-mono text-text">{citation.evidence_id}</span></div>
            <p>
              This fact was extracted deterministically and reconciled against the company&apos;s Draft Red Herring Prospectus (DRHP) or Red Herring Prospectus (RHP) filed with the Securities and Exchange Board of India (SEBI).
            </p>
          </div>
        </div>

        {/* Footer */}
        <div className="px-5 py-3 border-t border-border bg-surface-raised flex items-center justify-between">
          <button
            onClick={onClose}
            className="px-3 py-1.5 rounded border border-border text-xs text-text hover:bg-surface transition-colors"
          >
            Close
          </button>
          {(() => {
            return pdfAvailable && pdfPath ? (
              <a
                href={`${pdfPath}#page=${citation.page_number || 1}`}
                data-testid="evidence-open-pdf"
                className="px-3.5 py-1.5 rounded bg-primary text-primary-contrast text-xs font-medium hover:bg-primary-hover transition-colors flex items-center space-x-1.5 shadow-xs"
              >
                <FileText className="w-3.5 h-3.5" />
                <span>Open filing PDF (page {citation.page_number})</span>
              </a>
            ) : (
              <span className="text-[11px] text-text-subtle" data-testid="evidence-pdf-unavailable">
                Filing page {citation.page_number} (source file not available)
              </span>
            );
          })()}
        </div>
      </div>
    </div>
  );
};
