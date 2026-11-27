import React, { useState } from 'react';
import { authClient } from '../../auth/authClient';
import { setHandoff } from '../../auth/handoff';
import {
  AuthLayout,
  FormMessage,
  LinkButton,
  PrimaryButton,
  TextField,
  describeError,
} from '../../components/auth/AuthLayout';
import { PasswordPolicy, policyChecks } from '../../components/auth/PasswordPolicy';

export const SignUpPage: React.FC<{ onNavigate: (path: string) => void }> = ({ onNavigate }) => {
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const policyOk = policyChecks(password, email).every((c) => c.ok);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await authClient.register(email.trim(), password, name.trim() || undefined);
      // Same next step whether or not the address already has an account
      setHandoff(email.trim(), true);
      onNavigate('/verify-email');
    } catch (err) {
      setError(describeError(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <AuthLayout
      title="Create your account"
      subtitle="Practise with virtual money and use the AI summaries and Financial Terms chat."
      onNavigate={onNavigate}
      testId="signup-page"
      footer={
        <>
          Already have an account? <LinkButton onClick={() => onNavigate('/signin')}>Sign in</LinkButton>
        </>
      }
    >
      <form onSubmit={submit} className="space-y-4" noValidate>
        <TextField
          label="Display name (optional)"
          autoComplete="nickname"
          maxLength={100}
          value={name}
          onChange={(e) => setName(e.target.value)}
        />
        <TextField
          label="Email"
          type="email"
          autoComplete="email"
          required
          value={email}
          onChange={(e) => setEmail(e.target.value)}
        />
        <TextField
          label="Password"
          type="password"
          autoComplete="new-password"
          required
          value={password}
          onChange={(e) => setPassword(e.target.value)}
        />
        <PasswordPolicy password={password} email={email} />
        {error && <FormMessage kind="error">{error}</FormMessage>}
        <PrimaryButton busy={busy} disabled={!email || !policyOk}>
          {busy ? 'Creating account…' : 'Create account'}
        </PrimaryButton>
        <p className="text-[13px] text-text-subtle">
          We will email a 6-digit code to confirm the address. RegIntel Finance is an educational project: virtual money
          only, never investment advice.
        </p>
      </form>
    </AuthLayout>
  );
};
