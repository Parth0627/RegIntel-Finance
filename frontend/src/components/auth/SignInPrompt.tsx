import React from 'react';
import { Lock } from 'lucide-react';

/**
 * Navigates inside the single-page app from components that have no onNavigate prop:
 * App.tsx listens for popstate and re-reads the address.
 */
export const goTo = (path: string): void => {
  window.history.pushState({}, '', path);
  window.dispatchEvent(new PopStateEvent('popstate'));
};

/** The sign-in address that brings the reader back to this page afterwards. */
export const signInHere = (): string => {
  const here = window.location.pathname + window.location.search;
  return `/signin?returnTo=${encodeURIComponent(here)}`;
};

/** Shown in place of an AI feature when nobody is signed in. Makes no API call. */
export const SignInPrompt: React.FC<{ feature: string; compact?: boolean }> = ({ feature, compact }) => (
  <div
    data-testid="sign-in-prompt"
    className={`rounded-card border border-border bg-surface-raised flex ${
      compact ? 'items-center gap-3 p-3' : 'flex-col items-center text-center gap-3 p-6'
    }`}
  >
    <span className="w-9 h-9 shrink-0 rounded-full bg-primary-soft text-primary flex items-center justify-center">
      <Lock className="w-4 h-4" aria-hidden="true" />
    </span>
    <div className={compact ? 'flex-1 min-w-0' : ''}>
      <p className="text-[15px] font-medium text-text">Sign in to use this</p>
      <p className="text-sm text-text-muted">{feature} is available to signed-in users. It&apos;s free.</p>
    </div>
    <div className="flex items-center gap-2">
      <button
        type="button"
        onClick={() => goTo(signInHere())}
        className="h-10 px-5 rounded-full bg-primary text-primary-contrast text-sm font-medium hover:bg-primary-hover transition-colors"
      >
        Sign in
      </button>
      <button
        type="button"
        onClick={() => goTo('/signup')}
        className="h-10 px-4 rounded-full border border-border text-text text-sm hover:bg-surface transition-colors"
      >
        Create account
      </button>
    </div>
  </div>
);
