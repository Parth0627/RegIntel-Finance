import React, { useState, useEffect } from 'react';
import { FreshnessBar } from '../components/domain/FreshnessBar';
import { ComparisonTable } from '../components/domain/ComparisonTable';
import { CompareCharts } from '../components/domain/CompareCharts';
import { EvidenceModal } from '../components/domain/EvidenceModal';
import { MarketFooter } from '../components/domain/MarketFooter';
import { useAuth } from '../auth/AuthContext';
import { SignInPrompt } from '../components/auth/SignInPrompt';
import {
  apiClient,
  InstrumentItem,
  CompareResponseData,
  ComparePricesResponseData,
  CompareShareholdingResponseData,
  ChatCitation,
  ChatQueryResponseData,
} from '../api/client';
import {
  ArrowLeft,
  ArrowLeftRight,
  ShieldCheck,
  Send,
  MessageSquare,
  Sparkles,
  ExternalLink,
  AlertCircle,
  HelpCircle,
} from 'lucide-react';

interface StockPageProps {
  symbol: string;
  onNavigate: (path: string) => void;
}

export const StockPage: React.FC<StockPageProps> = ({ symbol, onNavigate }) => {
  const { isAuthenticated } = useAuth();
  const [instrument, setInstrument] = useState<InstrumentItem | null>(null);
  const [tier, setTier] = useState<'BEGINNER' | 'EXPERT'>('BEGINNER');
  const [compareData, setCompareData] = useState<CompareResponseData | null>(null);
  const [pricesData, setPricesData] = useState<ComparePricesResponseData | null>(null);
  const [shareholdingData, setShareholdingData] = useState<CompareShareholdingResponseData | null>(null);
  const [selectedRange, setSelectedRange] = useState<string>('1Y');

  // Q&A State
  const [chatQuestion, setChatQuestion] = useState<string>('');
  const [chatLoading, setChatLoading] = useState<boolean>(false);
  const [chatResponse, setChatResponse] = useState<ChatQueryResponseData | null>(null);

  // Evidence Modal State
  const [activeCitation, setActiveCitation] = useState<ChatCitation | null>(null);
  const [isEvidenceOpen, setIsEvidenceOpen] = useState<boolean>(false);

  // Load instrument data
  useEffect(() => {
    const loadStock = async () => {
      try {
        const resp = await apiClient.getInstrument(symbol);
        if (resp.data) {
          setInstrument(resp.data);
          // Compare with itself to generate single-stock scorecard
          const compRes = await apiClient.compare({
            instrument_ids: [resp.data.instrument_id, resp.data.instrument_id],
            tier: tier,
          });
          if (compRes.data) {
            setCompareData(compRes.data);
          }
          // Fetch prices
          const pRes = await apiClient.getComparePrices([resp.data.instrument_id], selectedRange).catch(() => null);
          if (pRes?.data) {
            setPricesData(pRes.data);
          }
          // Fetch shareholding
          const sRes = await apiClient.getCompareShareholding([resp.data.instrument_id]).catch(() => null);
          if (sRes?.data) {
            setShareholdingData(sRes.data);
          }
        }
      } catch (err) {
        console.error('Failed to load stock data:', err);
      }
    };
    loadStock();
  }, [symbol, tier, selectedRange]);

  const handleAskFiling = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!chatQuestion.trim()) return;

    setChatLoading(true);
    try {
      const resp = await apiClient.queryChat({
        question: chatQuestion,
        company_ids: instrument ? [instrument.symbol] : [symbol],
      });
      if (resp.data) {
        setChatResponse(resp.data);
      }
    } catch (err) {
      console.error('Chat query failed:', err);
    } finally {
      setChatLoading(false);
    }
  };

  const hasFilingEvidence = instrument?.has_filing_evidence ?? false;

  return (
    <div className="w-full py-4 space-y-4">
      {/* 1. Freshness Status Bar */}
      <FreshnessBar />

      {/* 2. Stock Header Profile */}
      <div className="bg-surface border border-border rounded-lg p-5 flex flex-wrap items-center justify-between gap-4">
        <div className="space-y-1">
          <div className="flex items-center space-x-2">
            <button
              onClick={() => onNavigate('/compare')}
              className="p-1 rounded text-text-subtle hover:text-text hover:bg-surface-raised transition-colors mr-1"
              title="Back to Compare"
            >
              <ArrowLeft className="w-4 h-4" />
            </button>
            <h1 className="text-xl font-bold text-text tracking-tight">{instrument?.name || symbol}</h1>
            <span className="font-mono text-xs px-2 py-0.5 rounded bg-surface-raised border border-border text-text-muted font-bold">
              {symbol}
            </span>
            <span className="text-xs px-2 py-0.5 rounded bg-primary-soft text-primary font-mono">
              {instrument?.size_bucket || 'SMALL'}
            </span>
          </div>

          <div className="flex flex-wrap items-center gap-3 text-xs text-text-subtle pl-7">
            <span>ISIN: <strong className="font-mono text-text">{instrument?.isin || '—'}</strong></span>
            <span>Exchange: <strong className="text-text">{instrument?.exchange || 'NSE'}</strong></span>
            {instrument?.sector && <span>Sector: <strong className="text-text">{instrument.sector}</strong></span>}
            {hasFilingEvidence && (
              <span className="flex items-center space-x-1 text-success font-medium">
                <ShieldCheck className="w-3.5 h-3.5" />
                <span>SEBI DRHP/RHP Filings Ingested</span>
              </span>
            )}
          </div>
        </div>

        {/* Compare with button & Chat */}
        <div className="flex items-center space-x-3">
          <a
            href={`/terms?ticker=${encodeURIComponent(symbol)}`}
            className="px-3.5 py-1.5 rounded bg-surface border border-border text-text hover:bg-surface-raised text-xs font-medium transition-colors flex items-center space-x-1.5 shadow-sm"
            title="Ask terms chatbot about metrics for this stock"
          >
            <HelpCircle className="w-3.5 h-3.5 text-primary" />
            <span>Ask Terms Chat</span>
          </a>
          <button
            onClick={() => onNavigate(`/compare?ids=${symbol}`)}
            className="px-3.5 py-1.5 rounded bg-primary text-primary-contrast text-xs font-medium hover:bg-primary-hover transition-colors flex items-center space-x-1.5 shadow-sm"
          >
            <ArrowLeftRight className="w-3.5 h-3.5" />
            <span>Compare with other stocks...</span>
          </button>
        </div>
      </div>

      {/* 3. Rebased Prices & Shareholding Charts */}
      {pricesData && (
        <CompareCharts
          instruments={compareData?.instruments.slice(0, 1) || []}
          pricesData={pricesData}
          shareholdingData={shareholdingData}
          selectedRange={selectedRange}
          onRangeChange={(r) => setSelectedRange(r)}
        />
      )}

      {/* 4. Single-Stock Scorecard Table */}
      {compareData && (
        <div className="space-y-2">
          <div className="flex items-center justify-between">
            <h3 className="text-xs font-semibold text-text uppercase tracking-wider font-mono">
              Parameter Scorecard
            </h3>
            <div className="flex items-center space-x-1 bg-surface p-0.5 rounded border border-border">
              <button
                onClick={() => setTier('BEGINNER')}
                className={`px-2.5 py-0.5 rounded text-[13px] font-medium transition-colors ${
                  tier === 'BEGINNER' ? 'bg-primary text-primary-contrast' : 'text-text-muted hover:text-text'
                }`}
              >
                Beginner
              </button>
              <button
                onClick={() => setTier('EXPERT')}
                className={`px-2.5 py-0.5 rounded text-[13px] font-medium transition-colors ${
                  tier === 'EXPERT' ? 'bg-primary text-primary-contrast' : 'text-text-muted hover:text-text'
                }`}
              >
                Expert
              </button>
            </div>
          </div>

          <ComparisonTable
            instruments={compareData.instruments.slice(0, 1)}
            metricRows={compareData.metric_rows}
            tier={tier}
            onOpenEvidence={(citation) => {
              setActiveCitation(citation);
              setIsEvidenceOpen(true);
            }}
          />
        </div>
      )}

      {/* 5. Filing Q&A Panel (M2.5) */}
      <div className="bg-surface border border-border rounded-lg p-5 space-y-4">
        <div className="flex items-center justify-between border-b border-border pb-3">
          <div className="flex items-center space-x-2">
            <MessageSquare className="w-4 h-4 text-primary" />
            <h3 className="text-xs font-semibold text-text">
              Ask About This Company&apos;s SEBI Filings (Graph-Augmented RAG)
            </h3>
          </div>
          {hasFilingEvidence ? (
            <span className="px-2 py-0.5 rounded bg-success-soft text-success text-[13px] font-mono">
              Covered Company
            </span>
          ) : (
            <span className="px-2 py-0.5 rounded bg-surface-raised border border-border text-text-subtle text-[13px] font-mono">
              Market Data Only
            </span>
          )}
        </div>

        {hasFilingEvidence && !isAuthenticated ? (
          <SignInPrompt feature="Asking questions about this company's filings" compact />
        ) : hasFilingEvidence ? (
          <div className="space-y-4">
            <form onSubmit={handleAskFiling} className="flex gap-2">
              <input
                type="text"
                value={chatQuestion}
                onChange={(e) => setChatQuestion(e.target.value)}
                placeholder={`Ask about ${symbol}'s subsidiaries, promoters, revenue, or risk factors...`}
                className="flex-1 px-3.5 py-2 rounded border border-border bg-surface-raised text-xs text-text placeholder:text-text-subtle focus:outline-none focus:ring-1 focus:ring-primary"
              />
              <button
                type="submit"
                disabled={chatLoading || !chatQuestion.trim()}
                className="px-4 py-2 rounded bg-primary text-primary-contrast text-xs font-medium hover:bg-primary-hover transition-colors flex items-center space-x-1.5 disabled:opacity-50"
              >
                {chatLoading ? (
                  <Sparkles className="w-3.5 h-3.5 animate-spin" />
                ) : (
                  <Send className="w-3.5 h-3.5" />
                )}
                <span>Ask</span>
              </button>
            </form>

            {/* Suggested Prompts */}
            <div className="flex flex-wrap items-center gap-1.5 text-[13px] text-text-subtle">
              <span>Suggested:</span>
              {[
                `Who are the subsidiaries of ${symbol}?`,
                `What was ${symbol}'s revenue in FY2024?`,
                `Who are the promoters of ${symbol}?`,
              ].map((s) => (
                <button
                  key={s}
                  type="button"
                  onClick={() => setChatQuestion(s)}
                  className="px-2 py-0.5 rounded bg-surface-raised border border-border hover:border-primary text-text-muted hover:text-text transition-colors"
                >
                  {s}
                </button>
              ))}
            </div>

            {/* Answer Display */}
            {chatResponse && (
              <div className="p-4 rounded bg-surface-raised border border-border space-y-3 text-xs">
                <div className="flex items-center justify-between text-[13px] font-mono text-text-subtle border-b border-border/60 pb-1.5">
                  <span>Route: <strong className="text-primary">{chatResponse.route}</strong></span>
                  <span>Latency: {chatResponse.warnings ? 'Verified' : 'Direct'}</span>
                </div>

                <div className="text-text leading-relaxed whitespace-pre-wrap">{chatResponse.answer}</div>

                {/* Evidence Chips */}
                {chatResponse.citations && chatResponse.citations.length > 0 && (
                  <div className="pt-2 border-t border-border/60 space-y-1.5">
                    <span className="text-[13px] uppercase tracking-wider text-text-subtle font-mono">
                      Supporting Filing Evidence:
                    </span>
                    <div className="flex flex-wrap gap-2">
                      {chatResponse.citations.map((cit, idx) => (
                        <button
                          key={idx}
                          type="button"
                          onClick={() => {
                            setActiveCitation(cit);
                            setIsEvidenceOpen(true);
                          }}
                          className="px-2.5 py-1 rounded bg-success-soft text-success border border-success/30 font-mono text-[13px] hover:bg-success/20 transition-colors flex items-center space-x-1"
                        >
                          <ShieldCheck className="w-3 h-3" />
                          <span>Page {cit.page_number}</span>
                          <ExternalLink className="w-2.5 h-2.5 opacity-70" />
                        </button>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            )}
          </div>
        ) : (
          <div className="p-4 rounded bg-surface-raised border border-border text-xs text-text-subtle flex items-start space-x-2.5">
            <AlertCircle className="w-4 h-4 text-warning flex-shrink-0 mt-0.5" />
            <p>
              Filing-level natural language Q&amp;A is currently available exclusively for companies with audited SEBI offer documents (~20 companies). Market quotes and fundamentals are sourced from official exchange constituents.
            </p>
          </div>
        )}
      </div>

      {/* 6. Evidence Modal */}
      <EvidenceModal
        isOpen={isEvidenceOpen}
        onClose={() => setIsEvidenceOpen(false)}
        citation={activeCitation}
      />

      {/* 7. Footer */}
      <MarketFooter />
    </div>
  );
};
export default StockPage;
