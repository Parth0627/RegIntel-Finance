import React, { useState, useEffect, useRef } from 'react';
import { Search, X, Plus, ShieldCheck, ArrowLeftRight } from 'lucide-react';
import { InstrumentItem, apiClient } from '../../api/client';

interface InstrumentPickerProps {
  selectedInstruments: InstrumentItem[];
  onAddInstrument: (instrument: InstrumentItem) => void;
  onRemoveInstrument: (instrumentId: string) => void;
  onReorderInstruments?: (instruments: InstrumentItem[]) => void;
  maxLimit?: number;
}

export const InstrumentPicker: React.FC<InstrumentPickerProps> = ({
  selectedInstruments,
  onAddInstrument,
  onRemoveInstrument,
  maxLimit = 10,
}) => {
  const [query, setQuery] = useState('');
  const [results, setResults] = useState<InstrumentItem[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [isOpen, setIsOpen] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);

  // Debounced search
  useEffect(() => {
    if (!query.trim()) {
      setResults([]);
      setIsLoading(false);
      return;
    }

    const timer = setTimeout(async () => {
      setIsLoading(true);
      try {
        const resp = await apiClient.searchInstruments({ query: query.trim(), limit: 12, demoSet: true });
        if (Array.isArray(resp.data)) {
          setResults(resp.data);
        } else if ((resp.data as any)?.instruments) {
          setResults((resp.data as any).instruments);
        }
      } catch (err) {
        console.error('Failed to search instruments', err);
        setResults([]);
      } finally {
        setIsLoading(false);
      }
    }, 200);

    return () => clearTimeout(timer);
  }, [query]);

  // Click outside listener
  useEffect(() => {
    const handleClickOutside = (e: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setIsOpen(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  const isSelected = (id: string) => selectedInstruments.some((inst) => inst.instrument_id === id);

  const getSizeBadgeColor = (bucket: string) => {
    switch (bucket.toUpperCase()) {
      case 'LARGE':
        return 'bg-primary-soft text-primary border-primary/20';
      case 'MID':
        return 'bg-info-soft text-info border-info/20';
      case 'SMALL':
        return 'bg-warning-soft text-warning border-warning/20';
      case 'MICRO':
        return 'bg-surface-raised text-text-muted border-border';
      default:
        return 'bg-surface text-text-subtle border-border';
    }
  };

  return (
    <div className="w-full space-y-3" ref={containerRef}>
      {/* Selected Instruments Chips Row */}
      <div className="flex flex-wrap items-center gap-2">
        <div className="text-xs font-medium text-text-muted flex items-center space-x-1.5 mr-1">
          <ArrowLeftRight className="w-3.5 h-3.5 text-text-subtle" />
          <span>Comparing ({selectedInstruments.length}/{maxLimit}):</span>
        </div>

        {selectedInstruments.length === 0 ? (
          <span className="text-xs text-text-subtle italic">No stocks selected. Search below to add up to {maxLimit} stocks.</span>
        ) : (
          selectedInstruments.map((inst, index) => (
            <div
              key={inst.instrument_id}
              data-testid={`selected-chip-${inst.symbol}`}
              className="group flex items-center space-x-2 pl-2.5 pr-1.5 py-1 rounded bg-surface border border-border text-xs text-text shadow-sm hover:border-primary/40 transition-colors"
            >
              <span className="w-4 h-4 rounded-full bg-surface-raised border border-border text-[10px] font-mono text-text-subtle flex items-center justify-center font-bold">
                {index + 1}
              </span>
              <span className="font-semibold">{inst.symbol}</span>
              <span className="text-text-muted truncate max-w-[120px] hidden sm:inline">{inst.name}</span>
              <span className={`px-1.5 py-0.2 rounded text-[10px] font-mono border ${getSizeBadgeColor(inst.size_bucket)}`}>
                {inst.size_bucket}
              </span>
              <button
                onClick={() => onRemoveInstrument(inst.instrument_id)}
                aria-label={`Remove ${inst.symbol}`}
                className="p-1 rounded text-text-subtle hover:text-danger hover:bg-danger-soft transition-colors ml-1"
              >
                <X className="w-3.5 h-3.5" />
              </button>
            </div>
          ))
        )}
      </div>

      {/* Search Input Field */}
      <div className="relative">
        <div className="relative flex items-center">
          <Search className="w-4 h-4 text-text-subtle absolute left-3.5 pointer-events-none" />
          <input
            type="text"
            data-testid="instrument-search-input"
            value={query}
            onChange={(e) => {
              setQuery(e.target.value);
              setIsOpen(true);
            }}
            onFocus={() => setIsOpen(true)}
            placeholder={`Search the 33 companies by name or symbol (e.g. TCS, HDFCBANK, WAAREEENER)...`}
            disabled={selectedInstruments.length >= maxLimit}
            className="w-full pl-10 pr-10 py-2 rounded border border-border bg-surface-raised text-text placeholder:text-text-subtle text-xs focus:outline-none focus:ring-1 focus:ring-primary focus:border-primary transition-all disabled:opacity-60 disabled:cursor-not-allowed"
          />
          {query && (
            <button
              onClick={() => {
                setQuery('');
                setResults([]);
              }}
              className="absolute right-3 p-1 text-text-subtle hover:text-text"
            >
              <X className="w-3.5 h-3.5" />
            </button>
          )}
        </div>

        {/* Dropdown Results */}
        {isOpen && query.trim() && (
          <div
            data-testid="instrument-search-results"
            className="absolute left-0 right-0 top-full mt-1.5 bg-surface border border-border rounded-lg shadow-xl max-h-80 overflow-y-auto z-30 divide-y divide-border/60"
          >
            {isLoading ? (
              <div className="p-4 text-center text-xs text-text-subtle animate-pulse">
                Searching stock universe...
              </div>
            ) : results.length === 0 ? (
              <div className="p-4 text-center text-xs text-text-subtle">
                No matching instruments found for &ldquo;{query}&rdquo;. Try another company name or ticker.
              </div>
            ) : (
              results.map((inst) => {
                const alreadySelected = isSelected(inst.instrument_id);
                const hasFilings = inst.has_filing_evidence || inst.coverage?.has_filing_evidence;

                return (
                  <div
                    key={inst.instrument_id}
                    onClick={() => {
                      if (!alreadySelected && selectedInstruments.length < maxLimit) {
                        onAddInstrument(inst);
                        setQuery('');
                        setIsOpen(false);
                      }
                    }}
                    className={`px-4 py-2.5 flex items-center justify-between transition-colors ${
                      alreadySelected
                        ? 'bg-surface-raised opacity-60 cursor-default'
                        : selectedInstruments.length >= maxLimit
                        ? 'opacity-40 cursor-not-allowed'
                        : 'hover:bg-surface-raised cursor-pointer'
                    }`}
                  >
                    <div className="space-y-0.5">
                      <div className="flex items-center space-x-2">
                        <span className="font-semibold text-text text-xs">{inst.symbol}</span>
                        <span className="text-text-muted text-xs truncate max-w-xs">{inst.name}</span>
                        <span className={`px-1.5 py-0.2 rounded text-[10px] font-mono border ${getSizeBadgeColor(inst.size_bucket)}`}>
                          {inst.size_bucket}
                        </span>
                      </div>
                      <div className="flex items-center space-x-3 text-[11px] text-text-subtle">
                        {inst.isin && <span>ISIN: {inst.isin}</span>}
                        {(inst.sector_group || inst.sector) && <span>• {inst.sector_group || inst.sector}</span>}
                        {hasFilings && (
                          <span className="flex items-center space-x-1 text-success font-medium">
                            <ShieldCheck className="w-3 h-3" />
                            <span>SEBI Filings Verified</span>
                          </span>
                        )}
                      </div>
                    </div>

                    <div className="flex items-center space-x-2">
                      {alreadySelected ? (
                        <span className="text-[11px] text-text-subtle font-mono">Added</span>
                      ) : (
                        <button
                          type="button"
                          className="px-2.5 py-1 rounded bg-primary text-primary-contrast text-xs font-medium hover:bg-primary-hover transition-colors flex items-center space-x-1"
                        >
                          <Plus className="w-3 h-3" />
                          <span>Add</span>
                        </button>
                      )}
                    </div>
                  </div>
                );
              })
            )}
          </div>
        )}
      </div>
    </div>
  );
};
