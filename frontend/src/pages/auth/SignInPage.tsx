import React, { useState } from 'react';
import { ApiError } from '../../api/http';
import { useAuth } from '../../auth/AuthContext';
import { peekHandoff, safeReturnTo, setHandoff } from '../../auth/handoff';
import {
  AuthLayout,
  FormMessage,
  LinkButton,
  PrimaryButton,
  TextField,
  describeError,
} from '../../components/auth/AuthLayout';

export const SignInPage: React.FC<{ onNavigate: (path: string) => void }> = ({ onNavigate }) => {
  const { login } = useAuth();
  const [email, setEmail] = useState(() => peekHandoff()?.email || '');
  const [password, setPassword] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [unverified, setUnverified] = useState(false);
  const returnTo = safeReturnTo();

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    setUnverified(false);
    try {
      const user = await login(email.trim(), password);
      onNavigate(returnTo || (user.role === 'ADMIN' ? '/admin' : '/'));
    } catch (err) {
      if (err instanceof ApiError && err.code === 'EMAIL_NOT_VERIFIED') {
        setUnverified(true);
      } else {
        setError(describeError(err));
      }
    } finally {
      setBusy(false);
    }
  };

  return (
    <AuthLayout
      title="Sign in"
      subtitle={returnTo ? 'Sign in to continue to that page.' : 'Welcome back to RegIntel Finance.'}
      onNavigate={onNavigate}
      testId="signin-page"
      footer={
        <>
          New here?{' '}
          <LinkButton onClick={() => onNavigate(`/signup${window.location.search}`)}>Create an account</LinkButton>
        </>
      }
    >
      <form onSubmit={submit} className="space-y-4" noValidate>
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
          autoComplete="current-password"
          required
          value={password}
          onChange={(e) => setPassword(e.target.value)}
        />
        <div className="flex justify-end -mt-1">
          <LinkButton
            className="text-sm"
            onClick={() => {
              if (email.trim()) setHandoff(email.trim(), false);
              onNavigate('/forgot-password');
            }}
          >
            Forgot password?
          </LinkButton>
        </div>
        {error && <FormMessage kind="error">{error}</FormMessage>}
        {unverified && (
          <FormMessage kind="info">
            Please confirm your email address first.{' '}
            <LinkButton
              onClick={() => {
                setHandoff(email.trim(), false);
                onNavigate('/verify-email');
              }}
            >
              Get a verification code
            </LinkButton>
          </FormMessage>
        )}
        <PrimaryButton busy={busy} disabled={!email || !password}>
          {busy ? 'Signing in…' : 'Sign in'}
        </PrimaryButton>
      </form>
    </AuthLayout>
  );
};
