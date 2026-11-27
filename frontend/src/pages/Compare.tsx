import React, { useState, useEffect, useCallback, useRef } from 'react';
import { FreshnessBar } from '../components/domain/FreshnessBar';
import { InstrumentPicker } from '../components/domain/InstrumentPicker';
import { ComparisonTable } from '../components/domain/ComparisonTable';
import { CompareCharts } from '../components/domain/CompareCharts';
import { CompareSummaryPanel } from '../components/domain/CompareSummaryPanel';
import { AtAGlanceSection } from '../components/domain/AtAGlanceSection';
import { EvidenceModal } from '../components/domain/EvidenceModal';
import { MarketFooter } from '../components/domain/MarketFooter';
import { useAuth } from '../auth/AuthContext';
import {
  apiClient,
  InstrumentItem,
  CompareResponseData,
  SummaryResponseData,
  ComparePricesResponseData,
  CompareShareholdingResponseData,
  ChatCitation,
} from '../api/client';
import { AlertTriangle, Share2, Layers, Check, ChevronDown, ChevronUp } from 'lucide-react';

const COMPARE_STATE_KEY = 'regintel_compare_selection';

interface SavedCompare {
  symbols: string[];
  range?: string;
}

function loadSavedCompare(): SavedCompare | null {
  try {
    const raw = localStorage.getItem(COMPARE_STATE_KEY);
    const parsed = raw ? JSON.parse(raw) : null;
    return parsed && Array.isArray(parsed.symbols) ? parsed : null;
  } catch {
    return null;
  }
}

function saveCompare(state: SavedCompare) {
  try {
    localStorage.setItem(COMPARE_STATE_KEY, JSON.stringify(state));
  } catch {
    /* storage unavailable: the page still works, it just will not remember */
  }
}

export const ComparePage: React.FC = () => {
  const { isAuthenticated: isSignedIn } = useAuth();
  // Segmented Tier (persisted per user)
  const [tier, setTier] = useState<'BEGINNER' | 'EXPERT'>(() => {
    const saved = localStorage.getItem('regintel_compare_tier');
    return saved === 'EXPERT' ? 'EXPERT' : 'BEGINNER';
  });

  const handleTierChange = (newTier: 'BEGINNER' | 'EXPERT') => {
    setTier(newTier);
    localStorage.setItem('regintel_compare_tier', newTier);
  };

  // Beginner view "See every number" toggle (persisted per user)
  const [seeEveryNumber, setSeeEveryNumber] = useState<boolean>(() => {
    return localStorage.getItem('regintel_see_every_number') === 'true';
  });

  const handleToggleSeeEveryNumber = () => {
    setSeeEveryNumber((prev) => {
      const next = !prev;
      localStorage.setItem('regintel_see_every_number', String(next));
      return next;
    });
  };

  // Instruments selection
  const [selectedInstruments, setSelectedInstruments] = useState<InstrumentItem[]>([]);
  // Stocks from a link that are outside the 33-company demo set (no verified filing data)
  const [droppedSymbols, setDroppedSymbols] = useState<string[]>([]);
  const [compareData, setCompareData] = useState<CompareResponseData | null>(null);
  const [summaryData, setSummaryData] = useState<SummaryResponseData | null>(null);
  const [pricesData, setPricesData] = useState<ComparePricesResponseData | null>(null);
  const [shareholdingData, setShareholdingData] = useState<CompareShareholdingResponseData | null>(null);

  const [selectedRange, setSelectedRange] = useState<string>(() => loadSavedCompare()?.range || '1Y');
  // Becomes true once the starting selection is restored, so the empty first render is never saved
  const restoredRef = useRef(false);
  // True after a partial restore: the saved selection is not overwritten until the user edits
  const keepSavedRef = useRef(false);
  const [isLoading, setIsLoading] = useState<boolean>(false);
  const [isSummaryLoading, setIsSummaryLoading] = useState<boolean>(false);
  const [isLimitReached, setIsLimitReached] = useState<boolean>(false);
  const [limitMessage, setLimitMessage] = useState<string | null>(null);
  const [shareCopied, setShareCopied] = useState<boolean>(false);

  // Evidence modal state
  const [activeCitation, setActiveCitation] = useState<ChatCitation | null>(null);
  const [isEvidenceOpen, setIsEvidenceOpen] = useState<boolean>(false);

  // Table cell hover highlight from summary
  const [highlightedMetricId, setHighlightedMetricId] = useState<string | null>(null);

  // Initialize from URL query parameters (if provided), otherwise start empty for user choice
  useEffect(() => {
    const initializeInstruments = async () => {
      const params = new URLSearchParams(window.location.search);
      const idsParam = params.get('ids') || params.get('symbols');

      try {
        if (idsParam) {
          const ids = idsParam.split(',').map((s) => s.trim()).filter(Boolean);
          const loaded: InstrumentItem[] = [];
          const dropped: string[] = [];
          for (const id of ids) {
            const resp = await apiClient.getInstrument(id).catch(() => null);
            if (resp?.data) {
              // Compare covers the demo set only; keep stocks whose filing status is unknown
              if (resp.data.has_filing_data === false) dropped.push(resp.data.symbol);
              else loaded.push(resp.data);
            }
          }
          setDroppedSymbols(dropped);
          if (loaded.length > 0) {
            setSelectedInstruments(loaded);
            return;
          }
        }
        // No ids in the URL (for example, coming back from another page): restore the last selection
        const saved = loadSavedCompare();
        if (saved?.symbols.length) {
          // Retry briefly: a slow or busy API must not lose the saved comparison
          let restored: InstrumentItem[] = [];
          for (let attempt = 0; attempt < 4; attempt++) {
            if (attempt > 0) await new Promise((r) => setTimeout(r, 600 * attempt));
            restored = (
              await Promise.all(saved.symbols.map((sym) => apiClient.getInstrument(sym).catch(() => null)))
            )
              .map((r) => r?.data)
              .filter((d): d is InstrumentItem => Boolean(d) && d!.has_filing_data !== false);
            if (restored.length === saved.symbols.length) break;
          }
          // Keep the saved list untouched unless every stock came back; the user's own add or
          // remove saves again (see handleAdd / handleRemove)
          if (restored.length < saved.symbols.length) keepSavedRef.current = true;
          setSelectedInstruments(restored);
          return;
        }
        // Nothing saved: let the user choose freely
        setSelectedInstruments([]);
      } catch (err) {
        console.error('Error initializing comparison instruments:', err);
      } finally {
        restoredRef.current = true;
      }
    };

    initializeInstruments();
  }, []);

  // Remember the selection and price range until the user removes the stocks
  useEffect(() => {
    if (!restoredRef.current || keepSavedRef.current) return;
    saveCompare({ symbols: selectedInstruments.map((i) => i.symbol), range: selectedRange });
  }, [selectedInstruments, selectedRange]);

  // Sync selected instruments with URL
  useEffect(() => {
    if (!restoredRef.current) return;
    const currentUrl = new URL(window.location.href);
    if (selectedInstruments.length > 0) {
      const symbols = selectedInstruments.map((i) => i.symbol).join(',');
      currentUrl.searchParams.set('ids', symbols);
    } else {
      currentUrl.searchParams.delete('ids');
      currentUrl.searchParams.delete('symbols');
    }
    window.history.replaceState({}, '', currentUrl.toString());
  }, [selectedInstruments]);

  // Fetch comparison metrics when instruments or tier changes
  const fetchComparisonData = useCallback(async () => {
    if (selectedInstruments.length < 2) {
      setCompareData(null);
      setPricesData(null);
      setShareholdingData(null);
      setSummaryData(null);
      return;
    }

    setIsLoading(true);
    const instrumentIds = selectedInstruments.map((i) => i.instrument_id);

    try {
      // 1. Fetch scorecard table
      const compRes = await apiClient.compare({
        instrument_ids: instrumentIds,
        tier: tier,
      });
      if (compRes.data) {
        setCompareData(compRes.data);
      }

      // 2. Fetch prices
      const priceRes = await apiClient.getComparePrices(instrumentIds, selectedRange).catch(() => null);
      if (priceRes?.data) {
        setPricesData(priceRes.data);
      }

      // 3. Fetch shareholding
      const shRes = await apiClient.getCompareShareholding(instrumentIds).catch(() => null);
      if (shRes?.data) {
        setShareholdingData(shRes.data);
      }
    } catch (err) {
      console.error('Failed to load comparison data', err);
    } finally {
      setIsLoading(false);
    }
  }, [selectedInstruments, tier, selectedRange]);

  // Fetch AI summary
  const fetchSummary = useCallback(async (forceRefresh: boolean = false) => {
    if (selectedInstruments.length < 2) return;
    // The AI summary needs an account; signed-out readers see a sign-in prompt instead
    if (!isSignedIn) {
      setSummaryData(null);
      return;
    }
    setIsSummaryLoading(true);
    setIsLimitReached(false);
    setLimitMessage(null);

    try {
      const sumRes = await apiClient.getCompareSummary({
        instrument_ids: selectedInstruments.map((i) => i.instrument_id),
        tier: tier,
        force_refresh: forceRefresh,
      });
      if (sumRes.data) {
        setSummaryData(sumRes.data);
      }
    } catch (err: any) {
      console.warn('Summary fetch failed or rate limited:', err);
      if (/limit|this hour|429/i.test(err?.message || '')) {
        setIsLimitReached(true);
        setLimitMessage(err.message);
      }
    } finally {
      setIsSummaryLoading(false);
    }
  }, [selectedInstruments, tier, isSignedIn]);

  useEffect(() => {
    fetchComparisonData();
  }, [fetchComparisonData]);

  useEffect(() => {
    fetchSummary();
  }, [fetchSummary]);

  // Add instrument handler
  const handleAdd = (inst: InstrumentItem) => {
    keepSavedRef.current = false;
    if (selectedInstruments.length < 10 && !selectedInstruments.some((i) => i.instrument_id === inst.instrument_id)) {
      setSelectedInstruments([...selectedInstruments, inst]);
    }
  };

  // Remove instrument handler
  const handleRemove = (id: string) => {
    keepSavedRef.current = false;
    setSelectedInstruments(selectedInstruments.filter((i) => i.instrument_id !== id));
  };

  // Share URL button
  const handleShare = () => {
    navigator.clipboard.writeText(window.location.href);
    setShareCopied(true);
    setTimeout(() => setShareCopied(false), 2000);
  };

  return (
    <div className="w-full py-4 space-y-4">
      {/* 1. Freshness Status Bar */}
      <FreshnessBar />

      {/* 2. Top Header and Share Action */}
      <div className="flex flex-wrap items-center justify-between gap-4 border-b border-border pb-4">
        <div>
          <h1 className="text-xl font-bold text-text tracking-tight flex items-center space-x-2">
            <Layers className="w-5 h-5 text-primary" />
            <span>Multi-Stock Comparison &amp; Parameter Scorecard</span>
          </h1>
          <p className="text-xs text-text-muted mt-0.5">
            Compare 2 to 10 instruments parameter-by-parameter with audited provenance and zero investment advice.
          </p>
        </div>

        <div className="flex items-center space-x-3">
          {/* Beginner / Expert Segmented Toggle */}
          <div
            data-testid="tier-segmented-toggle"
            className="flex items-center bg-surface p-1 rounded-md border border-border"
          >
            <button
              onClick={() => handleTierChange('BEGINNER')}
              className={`px-3 py-1 rounded text-xs font-medium transition-all ${
                tier === 'BEGINNER'
                  ? 'bg-primary text-primary-contrast shadow-sm'
                  : 'text-text-muted hover:text-text'
              }`}
            >
              Beginner View
            </button>
            <button
              onClick={() => handleTierChange('EXPERT')}
              className={`px-3 py-1 rounded text-xs font-medium transition-all ${
                tier === 'EXPERT'
                  ? 'bg-primary text-primary-contrast shadow-sm'
                  : 'text-text-muted hover:text-text'
              }`}
            >
              Expert View
            </button>
          </div>

          {/* Share Button */}
          <button
            onClick={handleShare}
            className="px-3 py-1.5 rounded border border-border bg-surface hover:bg-surface-raised text-xs text-text transition-colors flex items-center space-x-1.5"
            title="Copy shareable link with current stocks"
          >
            {shareCopied ? (
              <>
                <Check className="w-3.5 h-3.5 text-success" />
                <span className="text-success font-medium">Link Copied!</span>
              </>
            ) : (
              <>
                <Share2 className="w-3.5 h-3.5" />
                <span>Share</span>
              </>
            )}
          </button>
        </div>
      </div>

      {droppedSymbols.length > 0 && (
        <div
          data-testid="compare-dropped-note"
          className="p-3 rounded border border-border bg-surface-raised text-xs text-text-muted"
        >
          {droppedSymbols.join(', ')} {droppedSymbols.length === 1 ? 'is' : 'are'} not in the 33-company set with
          verified annual report data, so {droppedSymbols.length === 1 ? 'it was' : 'they were'} left out of this
          comparison.
        </div>
      )}

      {/* 3. Instrument Picker */}
      <InstrumentPicker
        selectedInstruments={selectedInstruments}
        onAddInstrument={handleAdd}
        onRemoveInstrument={handleRemove}
        maxLimit={10}
      />

      {/* 4. Comparability Warnings Banner (if triggered by mismatched sector or provenance) */}
      {compareData && compareData.warnings && compareData.warnings.length > 0 && (
        <div
          data-testid="comparability-warnings-banner"
          className="p-3.5 rounded bg-warning-soft border border-warning/40 text-xs text-warning space-y-1"
        >
          <div className="font-semibold flex items-center space-x-1.5">
            <AlertTriangle className="w-4 h-4 flex-shrink-0" />
            <span>Comparability Considerations:</span>
          </div>
          <ul className="list-disc list-inside space-y-0.5 text-[13px] text-text font-mono pl-1">
            {compareData.warnings.map((w, idx) => (
              <li key={idx}>
                <strong>[{w.code}]</strong> {w.message}
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* Empty State when < 2 instruments */}
      {selectedInstruments.length < 2 && (
        <div className="p-12 text-center text-xs text-text-subtle bg-surface border border-border rounded-lg space-y-2">
          <p className="font-semibold text-text text-sm">Select at least 2 stocks to begin comparison</p>
          <p>Use the search field above to add stocks across Nifty 500, Smallcap 250, and Microcap 250.</p>
        </div>
      )}

      {/* BEGINNER VIEW LAYOUT */}
      {selectedInstruments.length >= 2 && tier === 'BEGINNER' && (
        <div className="space-y-6">
          {/* 5A. "At a glance" Visual Comparison Cards */}
          <AtAGlanceSection
            instruments={compareData?.instruments || []}
            metricRows={compareData?.metric_rows || []}
            pricesData={pricesData}
            shareholdingData={shareholdingData}
            selectedRange={selectedRange}
            onRangeChange={(r) => setSelectedRange(r)}
            onAskQuestion={(question) => {
              window.location.href = `/terms?q=${encodeURIComponent(question)}`;
            }}
            onOpenEvidence={(citation) => {
              setActiveCitation(citation);
              setIsEvidenceOpen(true);
            }}
          />

          {/* 5B. Interactive Multi-Stock Graph Comparison Charts (Line, Area, Candlestick, Shareholding) */}
          <CompareCharts
            instruments={compareData?.instruments || []}
            pricesData={pricesData}
            shareholdingData={shareholdingData}
            selectedRange={selectedRange}
            onRangeChange={(r) => setSelectedRange(r)}
          />

          {/* 5C. Summary Panel (Simple Beginner Summary) */}
          <CompareSummaryPanel
            summaryData={summaryData}
            isLoading={isSummaryLoading}
            tier={tier}
            onTierChange={handleTierChange}
            onRegenerate={() => fetchSummary(true)}
            signedOut={!isSignedIn}
            limitMessage={limitMessage}
            onHoverValueId={(vid) => setHighlightedMetricId(vid)}
            onOpenEvidence={(citation) => {
              setActiveCitation(citation);
              setIsEvidenceOpen(true);
            }}
            onAskQuestion={(question) => {
              window.location.href = `/terms?q=${encodeURIComponent(question)}`;
            }}
            instruments={compareData?.instruments || []}
            metricRows={compareData?.metric_rows || []}
            isLimitReached={isLimitReached}
          />

          {/* 5D. Collapsible "See every number" Full Scorecard Table */}
          <div
            data-testid="see-every-number-panel"
            className="border border-border rounded-lg bg-surface overflow-hidden transition-all"
          >
            <button
              onClick={handleToggleSeeEveryNumber}
              className="w-full px-4 py-3 bg-surface hover:bg-surface-raised flex items-center justify-between text-left transition-colors border-b border-border/60"
              aria-expanded={seeEveryNumber}
            >
              <div className="flex items-center space-x-2">
                <span className="text-sm font-semibold text-text">See every number</span>
                <span className="text-xs text-text-subtle font-mono">
                  ({compareData?.metric_rows?.length || 0} financial parameters)
                </span>
              </div>
              <div className="flex items-center space-x-1 text-xs text-text-muted font-medium">
                <span>{seeEveryNumber ? 'Hide full scorecard' : 'Show full scorecard'}</span>
                {seeEveryNumber ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
              </div>
            </button>

            {seeEveryNumber && (
              <div className="p-4 space-y-6">
                {compareData ? (
                  <ComparisonTable
                    instruments={compareData.instruments}
                    metricRows={compareData.metric_rows}
                    tier={tier}
                    highlightedMetricId={highlightedMetricId}
                    onOpenEvidence={(citation) => {
                      setActiveCitation(citation);
                      setIsEvidenceOpen(true);
                    }}
                  />
                ) : (
                  <div className="p-8 text-center text-xs text-text-subtle animate-pulse">
                    Loading parameter scorecard data...
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      )}

      {/* EXPERT VIEW LAYOUT */}
      {selectedInstruments.length >= 2 && tier === 'EXPERT' && (
        <div className="space-y-6">
          {/* Charts Section */}
          <CompareCharts
            instruments={compareData?.instruments || []}
            pricesData={pricesData}
            shareholdingData={shareholdingData}
            selectedRange={selectedRange}
            onRangeChange={(r) => setSelectedRange(r)}
          />

          {/* Full Scorecard Comparison Table */}
          {compareData ? (
            <ComparisonTable
              instruments={compareData.instruments}
              metricRows={compareData.metric_rows}
              tier={tier}
              highlightedMetricId={highlightedMetricId}
              onOpenEvidence={(citation) => {
                setActiveCitation(citation);
                setIsEvidenceOpen(true);
              }}
            />
          ) : isLoading ? (
            <div className="p-12 text-center text-xs text-text-subtle animate-pulse bg-surface border border-border rounded-lg">
              Loading parameter scorecard data...
            </div>
          ) : null}

          {/* Detailed Summary Panel */}
          <CompareSummaryPanel
            summaryData={summaryData}
            isLoading={isSummaryLoading}
            tier={tier}
            onTierChange={handleTierChange}
            onRegenerate={() => fetchSummary(true)}
            signedOut={!isSignedIn}
            limitMessage={limitMessage}
            onHoverValueId={(vid) => setHighlightedMetricId(vid)}
            onOpenEvidence={(citation) => {
              setActiveCitation(citation);
              setIsEvidenceOpen(true);
            }}
            onAskQuestion={(question) => {
              window.location.href = `/terms?q=${encodeURIComponent(question)}`;
            }}
            instruments={compareData?.instruments || []}
            metricRows={compareData?.metric_rows || []}
            isLimitReached={isLimitReached}
          />
        </div>
      )}

      {/* 8. Evidence Modal */}
      <EvidenceModal
        isOpen={isEvidenceOpen}
        onClose={() => setIsEvidenceOpen(false)}
        citation={activeCitation}
      />

      {/* 9. Institutional Market Footer */}
      <MarketFooter />
    </div>
  );
};
export default ComparePage;
