import React, { useEffect, useRef, useState } from 'react';
import { ChevronDown } from 'lucide-react';

export type PortfolioTabId =
  | 'holdings'
  | 'decisions'
  | 'analytics'
  | 'behaviour'
  | 'attribution'
  | 'debrief'
  | 'extras'
  | 'report';

interface TabDef {
  id: PortfolioTabId;
  label: string;
}

const MAIN: TabDef[] = [
  { id: 'holdings', label: 'Holdings & Orders' },
  { id: 'decisions', label: 'Decisions' },
  { id: 'analytics', label: 'Analytics' },
  { id: 'behaviour', label: 'Behaviour' },
  { id: 'attribution', label: 'Return' },
  { id: 'debrief', label: 'Debrief' },
];

const MORE: TabDef[] = [
  { id: 'extras', label: 'Goals & Stress' },
  { id: 'report', label: 'Report' },
];

const pill = (active: boolean) =>
  `h-10 px-4 rounded-full text-[15px] whitespace-nowrap inline-flex items-center gap-2 transition-colors ${
    active ? 'bg-primary text-primary-contrast font-medium' : 'text-text-muted hover:text-text hover:bg-surface-raised'
  }`;

/** Portfolio section tabs as a wrapping pill row; the less used views sit in a "More" menu. */
export const PortfolioTabs: React.FC<{
  active: PortfolioTabId;
  onChange: (id: PortfolioTabId) => void;
  holdingsCount: number;
}> = ({ active, onChange, holdingsCount }) => {
  const [open, setOpen] = useState(false);
  const boxRef = useRef<HTMLDivElement>(null);
  const moreActive = MORE.find((t) => t.id === active);

  useEffect(() => {
    if (!open) return;
    const onDown = (e: MouseEvent) => {
      if (boxRef.current && !boxRef.current.contains(e.target as Node)) setOpen(false);
    };
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && setOpen(false);
    document.addEventListener('mousedown', onDown);
    document.addEventListener('keydown', onKey);
    return () => {
      document.removeEventListener('mousedown', onDown);
      document.removeEventListener('keydown', onKey);
    };
  }, [open]);

  return (
    <div
      role="tablist"
      aria-label="Portfolio sections"
      className="flex flex-wrap items-center gap-1 p-1 rounded-full border border-border bg-surface w-fit max-w-full"
      data-testid="portfolio-tabs"
    >
      {MAIN.map((t) => (
        <button
          key={t.id}
          type="button"
          role="tab"
          aria-selected={active === t.id}
          onClick={() => onChange(t.id)}
          className={pill(active === t.id)}
        >
          {t.id === 'holdings' ? `${t.label} (${holdingsCount})` : t.label}
        </button>
      ))}
      <div className="relative" ref={boxRef}>
        <button
          type="button"
          aria-haspopup="menu"
          aria-expanded={open}
          onClick={() => setOpen((o) => !o)}
          className={pill(Boolean(moreActive))}
          data-testid="portfolio-tabs-more"
        >
          {moreActive ? moreActive.label : 'More'}
          <ChevronDown className="w-4 h-4" aria-hidden="true" />
        </button>
        {open && (
          <div
            role="menu"
            className="absolute right-0 mt-2 min-w-[200px] rounded-panel border border-border bg-surface-raised shadow-lg p-1 z-30"
          >
            {MORE.map((t) => (
              <button
                key={t.id}
                type="button"
                role="menuitem"
                onClick={() => {
                  onChange(t.id);
                  setOpen(false);
                }}
                className={`w-full text-left h-10 px-3 rounded-control text-[15px] ${
                  active === t.id ? 'text-text font-medium bg-surface' : 'text-text-muted hover:text-text hover:bg-surface'
                }`}
              >
                {t.label}
              </button>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};
