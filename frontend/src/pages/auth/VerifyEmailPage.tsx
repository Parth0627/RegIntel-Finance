import React, { useEffect, useState } from 'react';
import { authClient } from '../../auth/authClient';
import { peekHandoff, setHandoff, takeHandoff } from '../../auth/handoff';
import {
  AuthLayout,
  FormMessage,
  LinkButton,
  PrimaryButton,
  TextField,
  describeError,
} from '../../components/auth/AuthLayout';
import { CodeStep } from '../../components/auth/CodeStep';

type Step = 'email' | 'code' | 'done';

export const VerifyEmailPage: React.FC<{ onNavigate: (path: string) => void }> = ({ onNavigate }) => {
  // Read without clearing (StrictMode runs initialisers twice), then clear once mounted
  const [initial] = useState(() => peekHandoff());
  useEffect(() => {
    takeHandoff();
  }, []);
  const [email, setEmail] = useState(initial?.email || '');
  const [step, setStep] = useState<Step>(initial?.codeSent ? 'code' : 'email');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const sendCode = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await authClient.resendCode(email.trim(), 'SIGNUP_VERIFY');
      setStep('code');
    } catch (err) {
      setError(describeError(err));
    } finally {
      setBusy(false);
    }
  };

  if (step === 'done') {
    return (
      <AuthLayout title="Email confirmed" onNavigate={onNavigate} testId="verify-done">
        <FormMessage kind="success">Your email address is confirmed. You can sign in now.</FormMessage>
        <PrimaryButton
          type="button"
          onClick={() => {
            setHandoff(email.trim(), false);
            onNavigate('/signin');
          }}
        >
          Sign in
        </PrimaryButton>
      </AuthLayout>
    );
  }

  return (
    <AuthLayout
      title="Confirm your email"
      subtitle={step === 'email' ? 'Enter the address you signed up with and we will send a new code.' : undefined}
      onNavigate={onNavigate}
      testId="verify-email-page"
      footer={
        <>
          Already confirmed? <LinkButton onClick={() => onNavigate('/signin')}>Sign in</LinkButton>
        </>
      }
    >
      {step === 'email' ? (
        <form onSubmit={sendCode} className="space-y-4" noValidate>
          <TextField
            label="Email"
            type="email"
            autoComplete="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
          />
          {error && <FormMessage kind="error">{error}</FormMessage>}
          <PrimaryButton busy={busy} disabled={!email}>
            {busy ? 'Sending…' : 'Send code'}
          </PrimaryButton>
        </form>
      ) : (
        <CodeStep
          email={email.trim()}
          purpose="SIGNUP_VERIFY"
          submitLabel="Confirm email"
          submit={async (code) => {
            await authClient.verifyEmail(email.trim(), code);
            setStep('done');
          }}
          onDifferentEmail={() => {
            setEmail('');
            setStep('email');
          }}
        />
      )}
    </AuthLayout>
  );
};
