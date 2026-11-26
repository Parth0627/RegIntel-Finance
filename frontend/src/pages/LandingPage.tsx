import React from 'react';
import { useAuth } from '../auth/AuthContext';
import { Building2, MessageSquareText, Shield, ArrowRight, Sparkles, Activity, Wallet } from 'lucide-react';

const MODULES = [
  {
    path: '/markets',
    icon: Activity,
    title: 'Market Overview',
    text: 'Nifty and Sensex benchmarks, sector performance medians, and small-cap movers screened against illiquidity skew.',
    cta: 'Explore Markets',
  },
  {
    path: '/intelligence',
    icon: Building2,
    title: 'Company Intelligence',
    text: 'Ownership and management graph, multi-year financial statements, and citations to the exact filing page.',
    cta: 'Launch Intelligence',
  },
  {
    path: '/compare',
    icon: MessageSquareText,
    title: 'Compare & Ask',
    text: 'Cross-company metric benchmarks, rebased price charts, grounded summaries, and filing Q&A.',
    cta: 'Launch Compare & Ask',
  },
  {
    path: '/portfolio',
    icon: Wallet,
    title: 'Virtual Portfolio',
    text: 'Practise with virtual money on the 33 covered companies and see how your choices played out. Not investment advice.',
    cta: 'Open Portfolio',
  },
];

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

      {/* Primary card: hero and the four product modules, filling the viewport */}
      <section
        data-primary-card
        className="rounded-card border border-border bg-surface p-card flex flex-col justify-center gap-8 min-h-[max(560px,calc(100vh-104px))]"
      >
      {/* Hero Section */}
      <div className="text-center space-y-3 max-w-3xl mx-auto">
        <div className="inline-flex items-center space-x-1.5 px-2.5 py-1 rounded-full text-[13px] font-mono bg-surface border border-border text-primary font-medium">
          <Sparkles className="w-3 h-3" />
          <span>SEBI Regulatory Filing Intelligence &amp; Market Analytics</span>
        </div>
        <h1 className="text-[36px] leading-[44px] font-semibold tracking-tight text-text">
          Institutional Corporate Intelligence
        </h1>
        <p className="text-[15px] text-text-muted leading-relaxed">
          Ground-truth extraction engine for Indian public offerings. High-precision corporate ownership graphs, financial performance metrics, verifiable document citations, and objective market benchmarks.
        </p>
      </div>

      {/* Four product modules: one row on wide screens, two by two below 1280 px */}
      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-card-gap" data-testid="module-cards">
        {MODULES.map((m) => (
          <div
            key={m.path}
            className="rounded-panel border border-border bg-surface-raised p-6 flex flex-col gap-5 hover:border-primary/40 transition-colors"
          >
            <div className="space-y-3 flex-1">
              <div className="w-10 h-10 rounded-control bg-primary-soft text-primary flex items-center justify-center">
                <m.icon className="w-5 h-5" aria-hidden="true" />
              </div>
              <div className="flex items-center gap-2">
                <h2 className="text-lg font-semibold text-text">{m.title}</h2>
                <span className="px-1.5 rounded text-[13px] font-mono bg-success-soft text-success font-semibold">LIVE</span>
              </div>
              <p className="text-sm text-text-muted leading-relaxed">{m.text}</p>
            </div>
            <button
              onClick={() => onNavigate(m.path)}
              className="w-full h-11 px-4 rounded-full bg-primary text-primary-contrast font-medium hover:bg-primary-hover transition-colors text-sm flex items-center justify-center gap-1.5"
            >
              <span>{m.cta}</span>
              <ArrowRight className="w-4 h-4" aria-hidden="true" />
            </button>
          </div>
        ))}
      </div>
      </section>
    </div>
  );
};
