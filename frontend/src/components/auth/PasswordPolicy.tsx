import React from 'react';

/** Mirrors the server policy (the server is the authority and returns the exact reason). */
export const MIN_LENGTH = 10;
export const MAX_BYTES = 72;

export interface PolicyCheck {
  label: string;
  ok: boolean;
}

export const policyChecks = (password: string, email = ''): PolicyCheck[] => {
  const bytes = new TextEncoder().encode(password.normalize('NFKC')).length;
  const local = email.split('@')[0]?.toLowerCase() || '';
  return [
    { label: `At least ${MIN_LENGTH} characters`, ok: password.length >= MIN_LENGTH },
    { label: `At most ${MAX_BYTES} bytes`, ok: bytes <= MAX_BYTES },
    {
      label: 'Does not contain your email name',
      ok: !(local.length >= 3 && password.toLowerCase().includes(local)),
    },
  ];
};

/** 0 to 4: a rough hint only (length and character variety). */
export const strengthScore = (password: string): number => {
  if (!password) return 0;
  let score = 0;
  if (password.length >= MIN_LENGTH) score++;
  if (password.length >= 14) score++;
  const kinds = [/[a-z]/, /[A-Z]/, /\d/, /[^A-Za-z0-9]/].filter((r) => r.test(password)).length;
  if (kinds >= 2) score++;
  if (kinds >= 3 && password.length >= 12) score++;
  return Math.min(score, 4);
};

const LABELS = ['Too short', 'Weak', 'Fair', 'Good', 'Strong'];

export const PasswordPolicy: React.FC<{ password: string; email?: string }> = ({ password, email }) => {
  const checks = policyChecks(password, email);
  const score = strengthScore(password);
  return (
    <div className="space-y-2" data-testid="password-policy">
      <div className="flex items-center gap-2" aria-hidden={!password}>
        <div className="flex-1 grid grid-cols-4 gap-1">
          {[1, 2, 3, 4].map((i) => (
            <span key={i} className={`h-1.5 rounded-full ${score >= i ? 'bg-primary' : 'bg-surface-raised border border-border'}`} />
          ))}
        </div>
        <span className="text-[13px] text-text-muted w-16 text-right" aria-live="polite">
          {password ? LABELS[score] : ''}
        </span>
      </div>
      <ul className="space-y-1 text-[13px]">
        {checks.map((c) => (
          <li key={c.label} className={c.ok && password ? 'text-success' : 'text-text-muted'}>
            <span aria-hidden="true">{c.ok && password ? '✓' : '·'}</span> {c.label}
          </li>
        ))}
        <li className="text-text-muted">
          <span aria-hidden="true">·</span> Not a commonly used password
        </li>
      </ul>
    </div>
  );
};
