import React, { useState, useEffect, useRef } from 'react';
import { BookOpen, ExternalLink, RefreshCw } from 'lucide-react';
import { learningApi, GlossaryTermDetail } from '../../api/learningApi';

interface TermPopoverProps {
  termId: string;
  termName?: string;
  onAskAboutTerm?: (termName: string) => void;
  children?: React.ReactNode;
}

export const TermPopover: React.FC<TermPopoverProps> = ({
  termId,
  termName,
  onAskAboutTerm,
  children,
}) => {
  const [isOpen, setIsOpen] = useState(false);
  const [termDetail, setTermDetail] = useState<GlossaryTermDetail | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const popoverRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const handleOutsideClick = (e: MouseEvent) => {
      if (popoverRef.current && !popoverRef.current.contains(e.target as Node)) {
        setIsOpen(false);
      }
    };
    if (isOpen) {
      document.addEventListener('mousedown', handleOutsideClick);
    }
    return () => document.removeEventListener('mousedown', handleOutsideClick);
  }, [isOpen]);

  const handleOpen = async (e: React.MouseEvent) => {
    e.stopPropagation();
    setIsOpen(!isOpen);
    if (!termDetail && !isLoading) {
      setIsLoading(true);
      try {
        const res = await learningApi.getTermDetail(termId);
        if (res.data) {
          setTermDetail(res.data);
        }
      } catch (err) {
        // Fallback gracefully
      } finally {
        setIsLoading(false);
      }
    }
  };

  return (
    <span className="relative inline-block" ref={popoverRef}>
      <button
        onClick={handleOpen}
        type="button"
        className="inline-flex items-center px-1.5 py-0.5 rounded bg-primary-soft text-primary hover:bg-primary/20 text-xs font-mono font-medium border border-primary/25 transition-colors cursor-pointer"
        title="Click to view definition"
      >
        {children || termName || termId}
      </button>

      {isOpen && (
        <div className="absolute left-0 bottom-full mb-1.5 w-72 rounded-lg border border-border bg-surface-raised shadow-xl p-3 z-30 text-xs space-y-2">
          <div className="flex items-center justify-between border-b border-border pb-1.5">
            <span className="font-semibold text-text flex items-center space-x-1.5">
              <BookOpen className="w-3.5 h-3.5 text-primary" />
              <span>{termDetail?.canonical_term || termName || termId}</span>
            </span>
            <span className="text-[10px] uppercase font-mono px-1 py-0.5 rounded bg-surface border border-border text-text-muted">
              {termDetail?.category || 'Glossary'}
            </span>
          </div>

          {isLoading ? (
            <div className="py-3 flex items-center justify-center space-x-2 text-text-muted">
              <RefreshCw className="w-3 h-3 animate-spin text-primary" />
              <span className="text-[11px]">Loading definition...</span>
            </div>
          ) : termDetail ? (
            <div className="space-y-1.5 text-text">
              <p className="text-[11px] leading-relaxed">
                {termDetail.plain_meaning || termDetail.definition_text}
              </p>
              {termDetail.how_to_read && (
                <div className="p-1.5 rounded bg-surface border border-border text-[10px] text-text-muted">
                  <span className="font-semibold text-text">How to read: </span>
                  {termDetail.how_to_read}
                </div>
              )}
            </div>
          ) : (
            <p className="text-[11px] text-text-muted">
              Curated statutory glossary definition available in the knowledge base.
            </p>
          )}

          {onAskAboutTerm && (
            <div className="pt-1.5 border-t border-border flex justify-end">
              <button
                onClick={(e) => {
                  e.stopPropagation();
                  setIsOpen(false);
                  onAskAboutTerm(termDetail?.canonical_term || termName || termId);
                }}
                className="text-[11px] text-primary hover:underline font-medium flex items-center space-x-1"
              >
                <span>Explain in chat</span>
                <ExternalLink className="w-2.5 h-2.5" />
              </button>
            </div>
          )}
        </div>
      )}
    </span>
  );
};
