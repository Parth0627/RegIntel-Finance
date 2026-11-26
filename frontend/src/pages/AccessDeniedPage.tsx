import React from 'react';
import { ShieldX, ArrowLeft, Home, ShieldCheck } from 'lucide-react';
import { ThemeToggle } from '../components/ui/ThemeToggle';
import { useAuth } from '../auth/AuthContext';

interface AccessDeniedPageProps {
  onNavigate: (path: string) => void;
}

export const AccessDeniedPage: React.FC<AccessDeniedPageProps> = ({ onNavigate }) => {
  const { isMockMode, switchUser } = useAuth();

  return (
    <div className="min-h-screen bg-bg flex flex-col justify-between p-6">
      {/* Top Bar */}
      <div className="flex items-center justify-between max-w-content w-full mx-auto">
        <div
          onClick={() => onNavigate('/')}
          className="flex items-center space-x-2.5 cursor-pointer"
        >
          <div className="w-6 h-6 rounded bg-primary flex items-center justify-center text-primary-contrast text-xs font-semibold">
            R
          </div>
          <span className="font-semibold text-sm tracking-tight text-text">RegIntel Finance</span>
        </div>
        <ThemeToggle />
      </div>

      {/* Main Card */}
      <div className="w-full max-w-md mx-auto my-auto text-center">
        <div className="rounded border border-border bg-surface-raised p-8 shadow-xs space-y-4">
          <div className="w-12 h-12 rounded-full bg-danger-soft text-danger flex items-center justify-center mx-auto">
            <ShieldX className="w-6 h-6" />
          </div>

          <div>
            <span className="px-2 py-0.5 rounded text-[13px] font-mono bg-surface border border-border text-danger font-medium uppercase">
              HTTP 403 Forbidden
            </span>
            <h1 className="text-xl font-bold tracking-tight text-text mt-2">
              You do not have access to this page
            </h1>
            <p className="text-xs text-text-muted mt-2 leading-relaxed">
              The administrative console is restricted to authorized platform operators. Your current account does not have administrative permissions.
            </p>
          </div>

          <div className="pt-2 space-y-2">
            <button
              onClick={() => onNavigate('/')}
              className="w-full py-2 px-4 rounded bg-primary text-primary-contrast font-semibold hover:bg-primary-hover transition-colors shadow-xs text-xs flex items-center justify-center space-x-1.5"
            >
              <Home className="w-3.5 h-3.5" />
              <span>Go to Landing Page</span>
            </button>

            <button
              onClick={() => onNavigate('/intelligence')}
              className="w-full py-2 px-4 rounded border border-border bg-surface text-text hover:bg-surface-raised transition-colors text-xs flex items-center justify-center space-x-1.5"
            >
              <ArrowLeft className="w-3.5 h-3.5" />
              <span>Return to Company Intelligence</span>
            </button>

            {isMockMode && (
              <button
                onClick={async () => {
                  await switchUser('ADMIN');
                  onNavigate('/admin');
                }}
                className="w-full py-2 px-4 rounded border border-primary/40 bg-primary-soft text-primary hover:bg-primary-soft/80 font-medium transition-colors text-xs flex items-center justify-center space-x-1.5"
              >
                <ShieldCheck className="w-3.5 h-3.5" />
                <span>Switch to Administrator (Demo Mode)</span>
              </button>
            )}
          </div>

          <div className="pt-2 border-t border-border">
            <button
              onClick={() => onNavigate('/admin/login')}
              className="text-[13px] text-primary hover:underline font-medium"
            >
              Administrator? Sign in to Admin Console &rarr;
            </button>
          </div>
        </div>
      </div>

      {/* Footer */}
      <div className="text-center text-[13px] text-text-muted max-w-md mx-auto">
        If you require operator privileges, contact your organization&apos;s system administrator.
      </div>
    </div>
  );
};

