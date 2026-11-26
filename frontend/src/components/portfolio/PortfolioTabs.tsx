import React from 'react';

export type PortfolioTabId = 'holdings' | 'decisions' | 'analytics' | 'behaviour' | 'attribution' | 'debrief';

const TABS: { id: PortfolioTabId; label: string }[] = [
  { id: 'holdings', label: 'Holdings & Orders' },
  { id: 'decisions', label: 'Decisions' },
  { id: 'analytics', label: 'Analytics' },
  { id: 'behaviour', label: 'Behaviour' },
  { id: 'attribution', label: 'Return' },
  { id: 'debrief', label: 'Debrief' },
];

const pill = (active: boolean) =>
  `h-10 px-4 rounded-full text-[15px] whitespace-nowrap inline-flex items-center gap-2 transition-colors ${
    active ? 'bg-primary text-primary-contrast font-medium' : 'text-text-muted hover:text-text hover:bg-surface-raised'
  }`;

/** Portfolio section tabs as a wrapping pill row. */
export const PortfolioTabs: React.FC<{
  active: PortfolioTabId;
  onChange: (id: PortfolioTabId) => void;
  holdingsCount: number;
}> = ({ active, onChange, holdingsCount }) => (
  <div
    role="tablist"
    aria-label="Portfolio sections"
    className="flex flex-wrap items-center gap-1 p-1 rounded-full border border-border bg-surface w-fit max-w-full"
    data-testid="portfolio-tabs"
  >
    {TABS.map((t) => (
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
  </div>
);
