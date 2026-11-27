import React from 'react';
import { LogoMark } from '../ui/LogoMark';
import { ThemeToggle } from '../ui/ThemeToggle';
import { ApiError } from '../../api/http';

/** Auth pages: a centred card on the canvas with the logo pill (spec section 4, "Auth pages"). */
export const AuthLayout: React.FC<{
  title: string;
  subtitle?: React.ReactNode;
  onNavigate: (path: string) => void;
  children: React.ReactNode;
  footer?: React.ReactNode;
  testId?: string;
}> = ({ title, subtitle, onNavigate, children, footer, testId }) => (
  <div className="min-h-screen bg-bg flex flex-col" data-testid={testId}>
    <header className="w-full max-w-content mx-auto px-gutter py-3 flex items-center justify-between">
      <button
        type="button"
        onClick={() => onNavigate('/')}
        className="h-12 pl-2 pr-4 rounded-full border border-border bg-surface-raised hover:bg-surface flex items-center gap-2 transition-colors"
        aria-label="RegIntel Finance home"
        data-testid="logo-pill"
      >
        <LogoMark className="w-8 h-8" />
        <span className="text-[16px] font-medium text-text whitespace-nowrap">RegIntel Finance</span>
      </button>
      <ThemeToggle className="w-10 h-10 rounded-full border border-border bg-surface-raised" />
    </header>
    <main className="flex-1 flex items-start justify-center px-gutter pt-8 pb-16">
      <section
        className="w-full max-w-[440px] rounded-card border border-border bg-surface p-8 space-y-6"
        aria-labelledby="auth-title"
      >
        <div className="space-y-2">
          <h1 id="auth-title" className="text-2xl font-semibold tracking-tight text-text">
            {title}
          </h1>
          {subtitle && <div className="text-sm text-text-muted leading-relaxed">{subtitle}</div>}
        </div>
        {children}
        {footer && <div className="pt-2 text-sm text-text-muted">{footer}</div>}
      </section>
    </main>
  </div>
);

export const TextField: React.FC<
  React.InputHTMLAttributes<HTMLInputElement> & { label: string; hint?: React.ReactNode; error?: string | null }
> = ({ label, hint, error, id, ...props }) => {
  const fieldId = id || `f-${label.toLowerCase().replace(/[^a-z0-9]+/g, '-')}`;
  const hintId = hint ? `${fieldId}-hint` : undefined;
  const errorId = error ? `${fieldId}-error` : undefined;
  return (
    <div className="space-y-1.5">
      <label htmlFor={fieldId} className="block text-sm font-medium text-text">
        {label}
      </label>
      <input
        id={fieldId}
        aria-describedby={[hintId, errorId].filter(Boolean).join(' ') || undefined}
        aria-invalid={error ? true : undefined}
        className="w-full h-11 px-3 rounded-control border border-border bg-surface-raised text-[15px] text-text placeholder:text-text-subtle focus:outline-none focus:border-primary"
        {...props}
      />
      {hint && (
        <div id={hintId} className="text-[13px] text-text-muted">
          {hint}
        </div>
      )}
      {error && (
        <div id={errorId} className="text-[13px] text-danger" role="alert">
          {error}
        </div>
      )}
    </div>
  );
};

export const PrimaryButton: React.FC<React.ButtonHTMLAttributes<HTMLButtonElement> & { busy?: boolean }> = ({
  busy,
  children,
  disabled,
  ...props
}) => (
  <button
    type="submit"
    disabled={disabled || busy}
    aria-busy={busy || undefined}
    className="w-full h-11 rounded-control bg-primary text-primary-contrast text-[15px] font-medium hover:bg-primary-hover transition-colors disabled:opacity-60 disabled:cursor-not-allowed"
    {...props}
  >
    {children}
  </button>
);

export const LinkButton: React.FC<React.ButtonHTMLAttributes<HTMLButtonElement>> = ({ children, className, ...props }) => (
  <button type="button" className={`text-primary font-medium hover:underline ${className || ''}`} {...props}>
    {children}
  </button>
);

export const FormMessage: React.FC<{ kind: 'error' | 'info' | 'success'; children: React.ReactNode }> = ({
  kind,
  children,
}) => (
  <div
    role={kind === 'error' ? 'alert' : 'status'}
    className={`rounded-control border px-3 py-2.5 text-sm ${
      kind === 'error'
        ? 'border-danger/40 bg-danger-soft text-danger'
        : kind === 'success'
          ? 'border-success/40 bg-success-soft text-success'
          : 'border-border bg-surface-raised text-text-muted'
    }`}
    data-testid={`form-${kind}`}
  >
    {children}
  </div>
);

/** a***@domain: shown on the code step so the user can tell which address was used. */
export const maskEmail = (email: string): string => {
  const [local, domain] = email.split('@');
  if (!domain) return email;
  return `${local.slice(0, 1)}${'*'.repeat(Math.max(2, Math.min(local.length - 1, 6)))}@${domain}`;
};

/** Plain-language message for an API error. Never says whether an account exists. */
export const describeError = (err: unknown): string => {
  if (err instanceof ApiError) {
    if (err.status === 429) {
      // Limits with their own wording (AI caps) explain themselves
      if (err.message && !/^Too many requests/i.test(err.message)) return err.message;
      const wait = err.retryAfter ?? 60;
      return `Too many attempts. Try again in ${wait} second${wait === 1 ? '' : 's'}.`;
    }
    return err.message || 'Something went wrong. Please try again.';
  }
  return 'Could not reach the server. Check your connection and try again.';
};
