import React, { useEffect, useState } from 'react';
import { ApiError } from '../../api/http';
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
import { PasswordPolicy, policyChecks } from '../../components/auth/PasswordPolicy';

type Step = 'email' | 'code' | 'password' | 'done';

/**
 * Password reset. /forgot-password starts at the email step; /reset-password continues with the
 * code (when the email was just entered) or asks for the email again after a reload.
 */
export const ResetPasswordPage: React.FC<{ onNavigate: (path: string) => void; startAtEmail?: boolean }> = ({
  onNavigate,
  startAtEmail,
}) => {
  // Read without clearing (StrictMode runs initialisers twice), then clear once mounted
  const [initial] = useState(() => peekHandoff());
  useEffect(() => {
    takeHandoff();
  }, []);
  const [email, setEmail] = useState(initial?.email || '');
  const [step, setStep] = useState<Step>(!startAtEmail && initial?.codeSent ? 'code' : 'email');
  const [resetToken, setResetToken] = useState<string | null>(null);
  const [password, setPassword] = useState('');
  const [confirm, setConfirm] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const requestCode = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await authClient.forgotPassword(email.trim());
      setStep('code');
    } catch (err) {
      setError(describeError(err));
    } finally {
      setBusy(false);
    }
  };

  const savePassword = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!resetToken) return;
    if (password !== confirm) {
      setError('The two passwords do not match.');
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await authClient.resetPassword(resetToken, password);
      setStep('done');
    } catch (err) {
      if (err instanceof ApiError && err.code === 'INVALID_RESET_TOKEN') {
        setError('This reset has expired. Start again to get a new code.');
        setResetToken(null);
        setStep('email');
      } else {
        setError(describeError(err));
      }
    } finally {
      setBusy(false);
    }
  };

  if (step === 'done') {
    return (
      <AuthLayout title="Password changed" onNavigate={onNavigate} testId="reset-done">
        <FormMessage kind="success">
          Your password has been changed. For your safety you have been signed out on every other device.
        </FormMessage>
        <PrimaryButton
          type="button"
          onClick={() => {
            setHandoff(email.trim(), false);
            onNavigate('/signin');
          }}
        >
          Sign in with the new password
        </PrimaryButton>
      </AuthLayout>
    );
  }

  const titles: Record<Exclude<Step, 'done'>, string> = {
    email: 'Reset your password',
    code: 'Enter the reset code',
    password: 'Choose a new password',
  };

  return (
    <AuthLayout
      title={titles[step]}
      subtitle={step === 'email' ? 'Enter your account email. If it has an account, we will send a 6-digit code.' : undefined}
      onNavigate={onNavigate}
      testId="reset-page"
      footer={
        <>
          Remembered it? <LinkButton onClick={() => onNavigate('/signin')}>Sign in</LinkButton>
        </>
      }
    >
      {step === 'email' && (
        <form onSubmit={requestCode} className="space-y-4" noValidate>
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
            {busy ? 'Sending…' : 'Send reset code'}
          </PrimaryButton>
        </form>
      )}
      {step === 'code' && (
        <CodeStep
          email={email.trim()}
          purpose="PASSWORD_RESET"
          submitLabel="Continue"
          submit={async (code) => {
            setResetToken(await authClient.verifyResetCode(email.trim(), code));
            setStep('password');
          }}
          onDifferentEmail={() => {
            setEmail('');
            setStep('email');
          }}
        />
      )}
      {step === 'password' && (
        <form onSubmit={savePassword} className="space-y-4" noValidate>
          <TextField
            label="New password"
            type="password"
            autoComplete="new-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
          <TextField
            label="Confirm new password"
            type="password"
            autoComplete="new-password"
            value={confirm}
            onChange={(e) => setConfirm(e.target.value)}
            error={confirm && confirm !== password ? 'The two passwords do not match.' : null}
          />
          <PasswordPolicy password={password} email={email} />
          {error && <FormMessage kind="error">{error}</FormMessage>}
          <PrimaryButton busy={busy} disabled={!policyChecks(password, email).every((c) => c.ok) || password !== confirm}>
            {busy ? 'Saving…' : 'Save new password'}
          </PrimaryButton>
          <p className="text-[13px] text-text-subtle">Saving signs you out on every other device.</p>
        </form>
      )}
    </AuthLayout>
  );
};
