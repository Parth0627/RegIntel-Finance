import React, { useState } from 'react';
import { ShieldCheck, Info, X } from 'lucide-react';

export const MarketFooter: React.FC = () => {
  const [isAboutOpen, setIsAboutOpen] = useState(false);

  return (
    <>
      <footer className="mt-8 border-t border-border bg-surface px-6 py-4 text-xs text-text-subtle flex flex-col space-y-3">
        {/* Top Disclaimer */}
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2 border-b border-border/60 pb-3">
          <div className="flex items-center space-x-2 text-text">
            <ShieldCheck className="w-4 h-4 text-primary flex-shrink-0" />
            <span className="font-semibold">RegIntel Regulatory & Market Analysis Platform</span>
          </div>
          <button
            onClick={() => setIsAboutOpen(true)}
            className="text-primary hover:underline font-medium text-left sm:text-right flex items-center space-x-1"
          >
            <Info className="w-3.5 h-3.5" />
            <span>About the Data & Provenance Classes</span>
          </button>
        </div>

        {/* Sources & Legal Notice */}
        <div className="flex flex-col space-y-1.5 text-[11px] leading-relaxed">
          <p>
            <strong className="text-text">Data Sources:</strong> SEBI offer documents (DRHP/RHP), NSE/BSE official index constituent lists, Angel One SmartAPI (direct broker market feed), and Yahoo Finance (unofficial rate-limited fallback).
          </p>
          <p className="font-mono text-[10px] text-text-muted">
            Statutory Legal Notice: Educational information, not investment advice. Not a SEBI-registered adviser or research analyst. Data may be delayed or incomplete. Never base trading decisions solely on algorithmic extractions or summaries.
          </p>
        </div>
      </footer>

      {/* About the Data Modal */}
      {isAboutOpen && (
        <div
          role="dialog"
          aria-modal="true"
          className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-sm animate-fade-in"
        >
          <div className="bg-surface border border-border rounded-lg shadow-xl max-w-2xl w-full max-h-[85vh] overflow-y-auto flex flex-col">
            <div className="px-5 py-4 border-b border-border flex items-center justify-between bg-surface-raised sticky top-0 z-10">
              <h3 className="text-sm font-semibold text-text flex items-center space-x-2">
                <Info className="w-4 h-4 text-primary" />
                <span>About the Data: Provenance Hierarchy & Methodology</span>
              </h3>
              <button
                onClick={() => setIsAboutOpen(false)}
                className="p-1 rounded text-text-muted hover:text-text hover:bg-surface"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <div className="p-6 space-y-4 text-xs text-text leading-relaxed">
              <p>
                RegIntel Finance enforces strict provenance classification on every number, chart point, and summary bullet displayed on the platform:
              </p>

              <div className="space-y-3 font-mono text-[11px]">
                <div className="p-3 rounded bg-success-soft border border-success/30 text-success">
                  <div className="font-bold flex items-center space-x-1">
                    <ShieldCheck className="w-3.5 h-3.5" />
                    <span>1. FILING_VERIFIED (Highest Assurance)</span>
                  </div>
                  <p className="font-sans text-text text-xs mt-1">
                    Extracted deterministically from statutory SEBI Draft Red Herring Prospectus (DRHP) or Red Herring Prospectus (RHP) offer documents. Every verified value is backed by an exact PDF page number and verbatim quote chip.
                  </p>
                </div>

                <div className="p-3 rounded bg-surface-raised border border-border text-text">
                  <div className="font-bold text-primary">2. CSV_IMPORTED</div>
                  <p className="font-sans text-text-muted text-xs mt-1">
                    Ingested from verified official exchange constituent lists (Nifty 500, Nifty Smallcap 250, Nifty Microcap 250) or periodic shareholding filings.
                  </p>
                </div>

                <div className="p-3 rounded bg-surface-raised border border-border text-text">
                  <div className="font-bold text-text">3. PROVIDER_REPORTED</div>
                  <p className="font-sans text-text-muted text-xs mt-1">
                    Real-time and EOD quote data provided via broker APIs (Angel One SmartAPI) or secondary historical price feeds. Stale or unadjusted values are explicitly flagged.
                  </p>
                </div>

                <div className="p-3 rounded bg-primary-soft border border-primary/30 text-primary">
                  <div className="font-bold">4. DERIVED (Weakest-Input Wins)</div>
                  <p className="font-sans text-text text-xs mt-1">
                    Computed mathematically from multiple data points (e.g. Debt-to-Equity, Net Profit Margin, Rebased Returns). Inherits the weakest input class automatically.
                  </p>
                </div>
              </div>

              <div className="space-y-1.5 pt-2 border-t border-border">
                <h4 className="font-semibold text-text">Non-Advisory Principles</h4>
                <p className="text-text-muted">
                  The platform never computes aggregate &ldquo;scores&rdquo;, overall rankings, or buy/sell verdicts. Comparisons are strictly parameter-by-parameter, highlighting leaders only on metrics where higher or lower values are unambiguously defined.
                </p>
              </div>
            </div>

            <div className="px-5 py-3 border-t border-border bg-surface-raised flex justify-end">
              <button
                onClick={() => setIsAboutOpen(false)}
                className="px-4 py-1.5 rounded bg-primary text-primary-contrast text-xs font-medium hover:bg-primary-hover transition-colors"
              >
                Understood
              </button>
            </div>
          </div>
        </div>
      )}
    </>
  );
};
