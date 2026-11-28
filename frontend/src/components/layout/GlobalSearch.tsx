import React, { useEffect, useRef, useState } from 'react';
import { Search, X, Building2, LineChart } from 'lucide-react';
import { apiClient, CompanySearchItem, InstrumentItem } from '../../api/client';

/**
 * Top-bar search over companies (Company Intelligence) and stocks (the 33-company demo set),
 * using the existing search endpoints. Presentation only: it navigates to existing routes.
 */
export const GlobalSearch: React.FC<{ onNavigate: (path: string) => void; buttonClassName: string }> = ({
  onNavigate,
  buttonClassName,
}) => {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState('');
  const [companies, setCompanies] = useState<CompanySearchItem[]>([]);
  const [stocks, setStocks] = useState<InstrumentItem[]>([]);
  const [loading, setLoading] = useState(false);
  const boxRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (open) setTimeout(() => inputRef.current?.focus(), 0);
    const onDown = (e: MouseEvent) => {
      if (boxRef.current && !boxRef.current.contains(e.target as Node)) setOpen(false);
    };
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && setOpen(false);
    if (open) {
      document.addEventListener('mousedown', onDown);
      document.addEventListener('keydown', onKey);
    }
    return () => {
      document.removeEventListener('mousedown', onDown);
      document.removeEventListener('keydown', onKey);
    };
  }, [open]);

  useEffect(() => {
    const q = query.trim();
    if (!q) {
      setCompanies([]);
      setStocks([]);
      return;
    }
    const t = setTimeout(async () => {
      setLoading(true);
      try {
        const [c, s] = await Promise.all([
          apiClient.searchCompanies(q).catch(() => null),
          apiClient.searchInstruments({ query: q, limit: 6, demoSet: true }).catch(() => null),
        ]);
        setCompanies((c?.data?.companies || []).slice(0, 6));
        setStocks(Array.isArray(s?.data) ? s!.data : []);
      } finally {
        setLoading(false);
      }
    }, 200);
    return () => clearTimeout(t);
  }, [query]);

  const pick = (path: string) => {
    setOpen(false);
    setQuery('');
    onNavigate(path);
  };

  return (
    <div className="relative" ref={boxRef}>
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        className={buttonClassName}
        aria-label="Search companies and stocks"
        aria-expanded={open}
        aria-controls="global-search"
        data-testid="global-search-button"
      >
        <Search className="w-5 h-5" strokeWidth={1.75} />
      </button>
      {open && (
        <div
          id="global-search"
          role="dialog"
          aria-label="Search companies and stocks"
          className="absolute right-0 mt-2 w-[min(420px,90vw)] rounded-md border border-border bg-surface-raised shadow-lg p-3 z-50"
        >
          <div className="flex items-center gap-2 h-11 px-3 rounded border border-border bg-surface">
            <Search className="w-4 h-4 text-text-muted" aria-hidden="true" />
            <input
              ref={inputRef}
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Company name or stock symbol"
              className="flex-1 bg-transparent text-[15px] text-text placeholder:text-text-subtle focus:outline-none"
              aria-label="Search query"
              data-testid="global-search-input"
            />
            {query && (
              <button type="button" onClick={() => setQuery('')} aria-label="Clear search" className="text-text-muted hover:text-text">
                <X className="w-4 h-4" />
              </button>
            )}
          </div>

          {query.trim() && (
            <div className="mt-2 max-h-80 overflow-y-auto" data-testid="global-search-results">
              {loading && <div className="px-2 py-2 text-sm text-text-muted">Searching…</div>}
              {!loading && companies.length === 0 && stocks.length === 0 && (
                <div className="px-2 py-2 text-sm text-text-muted">No company or stock matches “{query.trim()}”.</div>
              )}
              {companies.length > 0 && (
                <>
                  <div className="px-2 pt-2 pb-1 text-xs text-text-subtle">Companies</div>
                  <ul>
                    {companies.map((c) => (
                      <li key={c.company_id}>
                        <button
                          type="button"
                          onClick={() => pick(`/intelligence?company=${encodeURIComponent(c.company_id)}`)}
                          className="w-full flex items-center gap-2 px-2 py-2 rounded text-left hover:bg-surface"
                        >
                          <Building2 className="w-4 h-4 text-text-muted shrink-0" aria-hidden="true" />
                          <span className="text-[15px] text-text truncate">{c.canonical_name}</span>
                          <span className="ml-auto text-xs text-text-subtle shrink-0">{c.sector_group}</span>
                        </button>
                      </li>
                    ))}
                  </ul>
                </>
              )}
              {stocks.length > 0 && (
                <>
                  <div className="px-2 pt-2 pb-1 text-xs text-text-subtle">Stocks</div>
                  <ul>
                    {stocks.map((s) => (
                      <li key={s.instrument_id}>
                        <button
                          type="button"
                          onClick={() => pick(`/stock/${encodeURIComponent(s.symbol)}`)}
                          className="w-full flex items-center gap-2 px-2 py-2 rounded text-left hover:bg-surface"
                        >
                          <LineChart className="w-4 h-4 text-text-muted shrink-0" aria-hidden="true" />
                          <span className="text-[15px] font-medium text-text">{s.symbol}</span>
                          <span className="text-sm text-text-muted truncate">{s.name}</span>
                        </button>
                      </li>
                    ))}
                  </ul>
                </>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
};
