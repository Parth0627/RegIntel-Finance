import React from 'react';
import { useAuth } from '../auth/AuthContext';
import { Building2, MessageSquareText, Shield, ArrowRight, Sparkles, Activity } from 'lucide-react';

interface LandingPageProps {
  onNavigate: (path: string) => void;
}

export const LandingPage: React.FC<LandingPageProps> = ({ onNavigate }) => {
  const { role } = useAuth();
  const isAdmin = role === 'ADMIN';

  return (
    <div className="w-full py-4 space-y-4">
      {/* Admin Quick Banner */}
      {isAdmin && (
        <div className="p-4 rounded border border-primary/30 bg-primary-soft flex items-center justify-between shadow-2xs">
          <div className="flex items-center space-x-3">
            <div className="w-8 h-8 rounded bg-primary text-primary-contrast flex items-center justify-center font-bold">
              <Shield className="w-4 h-4" />
            </div>
            <div>
              <div className="text-xs font-semibold text-text">Administrator Console Available</div>
              <div className="text-[13px] text-text-muted">
                You are authenticated as a platform operator with access to pipeline controls and review queues.
              </div>
            </div>
          </div>
          <button
            onClick={() => onNavigate('/admin')}
            className="px-4 py-2 rounded bg-primary text-primary-contrast font-semibold hover:bg-primary-hover text-xs transition-colors shadow-xs flex items-center space-x-1.5"
          >
            <span>Open admin console</span>
            <ArrowRight className="w-3.5 h-3.5" />
          </button>
        </div>
      )}

      {/* Primary card: hero and the three product cards, filling the viewport */}
      <section
        data-primary-card
        className="rounded-card border border-border bg-surface p-card flex flex-col justify-center gap-10 min-h-[max(560px,calc(100vh-104px))]"
      >
      {/* Hero Section */}
      <div className="text-center space-y-4 max-w-3xl mx-auto">
        <div className="inline-flex items-center space-x-1.5 px-2.5 py-1 rounded-full text-[13px] font-mono bg-surface border border-border text-primary font-medium">
          <Sparkles className="w-3 h-3" />
          <span>SEBI Regulatory Filing Intelligence &amp; Market Analytics</span>
        </div>
        <h1 className="text-[40px] leading-[48px] font-semibold tracking-tight text-text">
          Institutional Corporate Intelligence
        </h1>
        <p className="text-base text-text-muted leading-relaxed">
          Ground-truth extraction engine for Indian public offerings. High-precision corporate ownership graphs, financial performance metrics, verifiable document citations, and objective market benchmarks.
        </p>
      </div>

      {/* Three Live Product Cards */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        {/* Card 1: Market Overview */}
        <div className="rounded border border-border bg-surface-raised p-6 shadow-xs flex flex-col justify-between space-y-6 hover:border-primary/40 transition-colors">
          <div className="space-y-3">
            <div className="w-10 h-10 rounded bg-primary-soft text-primary flex items-center justify-center">
              <Activity className="w-5 h-5" />
            </div>
            <div>
              <div className="flex items-center space-x-2">
                <h2 className="text-base font-bold text-text">Market Overview</h2>
                <span className="px-1.5 py-0.2 rounded text-[13px] font-mono bg-success-soft text-success font-semibold">
                  LIVE
                </span>
              </div>
              <p className="text-xs text-text-muted mt-1 leading-relaxed">
                Nifty and Sensex benchmarks, sector performance medians, and small-cap movers screened against illiquidity skew.
              </p>
            </div>
          </div>

          <div>
            <button
              onClick={() => onNavigate('/markets')}
              className="w-full py-2.5 px-4 rounded bg-primary text-primary-contrast font-semibold hover:bg-primary-hover transition-colors text-xs flex items-center justify-center space-x-1.5 shadow-xs"
            >
              <span>Explore Markets</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>

        {/* Card 2: Company Intelligence */}
        <div className="rounded border border-border bg-surface-raised p-6 shadow-xs flex flex-col justify-between space-y-6 hover:border-primary/40 transition-colors">
          <div className="space-y-3">
            <div className="w-10 h-10 rounded bg-primary-soft text-primary flex items-center justify-center">
              <Building2 className="w-5 h-5" />
            </div>
            <div>
              <div className="flex items-center space-x-2">
                <h2 className="text-base font-bold text-text">Company Intelligence</h2>
                <span className="px-1.5 py-0.2 rounded text-[13px] font-mono bg-success-soft text-success font-semibold">
                  LIVE
                </span>
              </div>
              <p className="text-xs text-text-muted mt-1 leading-relaxed">
                Deterministic corporate knowledge graph, structured multi-year financial statements, and bounding-box evidence citations across DRHPs.
              </p>
            </div>
          </div>

          <div>
            <button
              onClick={() => onNavigate('/intelligence')}
              className="w-full py-2.5 px-4 rounded bg-primary text-primary-contrast font-semibold hover:bg-primary-hover transition-colors text-xs flex items-center justify-center space-x-1.5 shadow-xs"
            >
              <span>Launch Intelligence</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>

        {/* Card 3: Compare & Ask */}
        <div className="rounded border border-border bg-surface-raised p-6 shadow-xs flex flex-col justify-between space-y-6 hover:border-primary/40 transition-colors">
          <div className="space-y-3">
            <div className="w-10 h-10 rounded bg-primary-soft text-primary flex items-center justify-center">
              <MessageSquareText className="w-5 h-5" />
            </div>
            <div>
              <div className="flex items-center space-x-2">
                <h2 className="text-base font-bold text-text">Compare &amp; Ask</h2>
                <span className="px-1.5 py-0.2 rounded text-[13px] font-mono bg-success-soft text-success font-semibold">
                  LIVE
                </span>
              </div>
              <p className="text-xs text-text-muted mt-1 leading-relaxed">
                Cross-company metric benchmarks, rebased price charts, AI-grounded summaries, and regulatory filing Q&amp;A.
              </p>
            </div>
          </div>

          <div>
            <button
              onClick={() => onNavigate('/compare')}
              className="w-full py-2.5 px-4 rounded bg-primary text-primary-contrast font-semibold hover:bg-primary-hover transition-colors text-xs flex items-center justify-center space-x-1.5 shadow-xs"
            >
              <span>Launch Compare &amp; Ask</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>
      </div>
      </section>
    </div>
  );
};
