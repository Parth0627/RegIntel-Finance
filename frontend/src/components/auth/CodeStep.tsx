import React, { useEffect, useState } from 'react';
import { ApiError } from '../../api/http';
import { authClient } from '../../auth/authClient';
import { CodePurpose } from '../../auth/types';
import { CodeInput } from './CodeInput';
import { FormMessage, LinkButton, PrimaryButton, describeError, maskEmail } from './AuthLayout';

const RESEND_SECONDS = 60;

export type CodeProblem = 'wrong' | 'expired' | 'attempts' | null;

/**
 * The code step shared by sign-up verification and password reset: masked email, six-box input,
 * a 60-second resend countdown, "Use a different email", a spam-folder tip, and clear states.
 */
export const CodeStep: React.FC<{
  email: string;
  purpose: CodePurpose;
  submit: (code: string) => Promise<void>;
  onDifferentEmail: () => void;
  submitLabel: string;
}> = ({ email, purpose, submit, onDifferentEmail, submitLabel }) => {
  const [code, setCode] = useState('');
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<CodeProblem>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [wrongCount, setWrongCount] = useState(0);
  const [seconds, setSeconds] = useState(RESEND_SECONDS);
  const [sentAt, setSentAt] = useState(() => Date.now());

  useEffect(() => {
    if (seconds <= 0) return;
    const t = window.setTimeout(() => setSeconds((s) => s - 1), 1000);
    return () => window.clearTimeout(t);
  }, [seconds]);

  const run = async (value: string) => {
    if (value.length !== 6 || busy) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      await submit(value);
    } catch (err) {
      if (err instanceof ApiError && err.code === 'INVALID_CODE') {
        // The server answers the same for wrong, expired and used-up codes (no hints to guessers);
        // after five tries the code is cancelled, so say so.
        const next = wrongCount + 1;
        setWrongCount(next);
        const expired = Date.now() - sentAt > 10 * 60 * 1000;
        setProblem(expired ? 'expired' : next >= 5 ? 'attempts' : 'wrong');
      } else {
        setError(describeError(err));
      }
      setCode('');
    } finally {
      setBusy(false);
    }
  };

  const resend = async () => {
    setError(null);
    setNotice(null);
    try {
      await authClient.resendCode(email, purpose);
      setSeconds(RESEND_SECONDS);
      setSentAt(Date.now());
      setProblem(null);
      setWrongCount(0);
      setNotice('A new code is on its way. Earlier codes no longer work.');
    } catch (err) {
      if (err instanceof ApiError && err.status === 429 && err.retryAfter) setSeconds(err.retryAfter);
      setError(describeError(err));
    }
  };

  return (
    <div className="space-y-5" data-testid="code-step">
      <p className="text-sm text-text-muted">
        We sent a 6-digit code to <strong className="text-text" data-testid="masked-email">{maskEmail(email)}</strong>. It
        expires in 10 minutes.
      </p>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          void run(code);
        }}
        className="space-y-4"
      >
        <CodeInput
          value={code}
          onChange={(v) => {
            setCode(v);
            if (problem === 'wrong') setProblem(null);
          }}
          onComplete={(v) => void run(v)}
          disabled={busy || problem === 'attempts' || problem === 'expired'}
          invalid={problem === 'wrong'}
        />
        {problem === 'wrong' && (
          <FormMessage kind="error">That code is not valid or has expired. Check the latest email or request a new code.</FormMessage>
        )}
        {problem === 'attempts' && (
          <FormMessage kind="error">Too many wrong attempts. This code no longer works: request a new code below.</FormMessage>
        )}
        {problem === 'expired' && <FormMessage kind="error">This code has expired. Request a new one below.</FormMessage>}
        {error && <FormMessage kind="error">{error}</FormMessage>}
        {notice && <FormMessage kind="info">{notice}</FormMessage>}
        <PrimaryButton busy={busy} disabled={code.length !== 6 || problem === 'attempts'}>
          {busy ? 'Checking…' : submitLabel}
        </PrimaryButton>
      </form>

      <div className="flex flex-wrap items-center justify-between gap-3 text-sm">
        {seconds > 0 ? (
          <span className="text-text-muted" data-testid="resend-countdown" aria-live="polite">
            Resend code in {seconds}s
          </span>
        ) : (
          <LinkButton onClick={() => void resend()} data-testid="resend-code">
            Resend code
          </LinkButton>
        )}
        <LinkButton onClick={onDifferentEmail}>Use a different email</LinkButton>
      </div>
      <p className="text-[13px] text-text-subtle">
        No email after a minute? Check your spam or junk folder, and make sure the address is spelled correctly.
      </p>
    </div>
  );
};
