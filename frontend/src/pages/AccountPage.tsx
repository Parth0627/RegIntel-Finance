import React, { useState } from 'react';
import { useAuth } from '../auth/AuthContext';
import { authClient } from '../auth/authClient';
import { FormMessage, TextField, describeError } from '../components/auth/AuthLayout';
import { PasswordPolicy, policyChecks } from '../components/auth/PasswordPolicy';

const Card: React.FC<{ title: string; children: React.ReactNode; tone?: 'danger'; testId?: string }> = ({
  title,
  children,
  tone,
  testId,
}) => (
  <section
    className={`rounded-card border bg-surface p-card space-y-4 ${tone === 'danger' ? 'border-danger/40' : 'border-border'}`}
    data-testid={testId}
  >
    <h2 className="text-lg font-semibold text-text">{title}</h2>
    {children}
  </section>
);

const Button: React.FC<React.ButtonHTMLAttributes<HTMLButtonElement> & { tone?: 'danger' }> = ({
  tone,
  className,
  ...props
}) => (
  <button
    type="submit"
    className={`h-11 px-5 rounded-control text-[15px] font-medium transition-colors disabled:opacity-60 ${
      tone === 'danger'
        ? 'border border-danger text-danger hover:bg-danger-soft'
        : 'bg-primary text-primary-contrast hover:bg-primary-hover'
    } ${className || ''}`}
    {...props}
  />
);

export const AccountPage: React.FC<{ onNavigate: (path: string) => void }> = ({ onNavigate }) => {
  const { user, adoptSession, refreshUser, clearSession } = useAuth();
  const [name, setName] = useState(user?.displayName || '');
  const [nameMsg, setNameMsg] = useState<{ kind: 'error' | 'success'; text: string } | null>(null);
  const [current, setCurrent] = useState('');
  const [next, setNext] = useState('');
  const [confirm, setConfirm] = useState('');
  const [pwMsg, setPwMsg] = useState<{ kind: 'error' | 'success'; text: string } | null>(null);
  const [deletePw, setDeletePw] = useState('');
  const [deleteOk, setDeleteOk] = useState(false);
  const [deleteMsg, setDeleteMsg] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);

  if (!user) return null;

  const saveName = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy('name');
    setNameMsg(null);
    try {
      await authClient.updateMe(name.trim() || null);
      await refreshUser();
      setNameMsg({ kind: 'success', text: 'Display name saved.' });
    } catch (err) {
      setNameMsg({ kind: 'error', text: describeError(err) });
    } finally {
      setBusy(null);
    }
  };

  const changePassword = async (e: React.FormEvent) => {
    e.preventDefault();
    if (next !== confirm) {
      setPwMsg({ kind: 'error', text: 'The two new passwords do not match.' });
      return;
    }
    setBusy('pw');
    setPwMsg(null);
    try {
      adoptSession(await authClient.changePassword(current, next));
      setCurrent('');
      setNext('');
      setConfirm('');
      setPwMsg({ kind: 'success', text: 'Password changed. Your other devices have been signed out.' });
    } catch (err) {
      setPwMsg({ kind: 'error', text: describeError(err) });
    } finally {
      setBusy(null);
    }
  };

  const deleteAccount = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy('delete');
    setDeleteMsg(null);
    try {
      await authClient.deleteAccount(deletePw);
      clearSession();
      onNavigate('/');
    } catch (err) {
      setDeleteMsg(describeError(err));
    } finally {
      setBusy(null);
    }
  };

  return (
    <div className="w-full max-w-3xl py-4 space-y-4" data-testid="account-page" data-primary-card>
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-text">Account</h1>
        <p className="text-sm text-text-muted mt-1">
          Signed in as <strong className="text-text">{user.email}</strong>
          {user.role === 'ADMIN' && ' (administrator)'}
        </p>
      </div>

      <Card title="Display name" testId="account-name">
        <form onSubmit={saveName} className="space-y-4 max-w-md">
          <TextField label="Display name" maxLength={100} value={name} onChange={(e) => setName(e.target.value)} />
          {nameMsg && <FormMessage kind={nameMsg.kind}>{nameMsg.text}</FormMessage>}
          <Button disabled={busy === 'name'}>{busy === 'name' ? 'Saving…' : 'Save name'}</Button>
        </form>
      </Card>

      <Card title="Change password" testId="account-password">
        <form onSubmit={changePassword} className="space-y-4 max-w-md">
          <TextField
            label="Current password"
            type="password"
            autoComplete="current-password"
            value={current}
            onChange={(e) => setCurrent(e.target.value)}
          />
          <TextField
            label="New password"
            type="password"
            autoComplete="new-password"
            value={next}
            onChange={(e) => setNext(e.target.value)}
          />
          <TextField
            label="Confirm new password"
            type="password"
            autoComplete="new-password"
            value={confirm}
            onChange={(e) => setConfirm(e.target.value)}
            error={confirm && confirm !== next ? 'The two new passwords do not match.' : null}
          />
          <PasswordPolicy password={next} email={user.email} />
          {pwMsg && <FormMessage kind={pwMsg.kind}>{pwMsg.text}</FormMessage>}
          <Button
            disabled={
              busy === 'pw' || !current || next !== confirm || !policyChecks(next, user.email).every((c) => c.ok)
            }
          >
            {busy === 'pw' ? 'Saving…' : 'Change password'}
          </Button>
        </form>
      </Card>

      <Card title="Delete account" tone="danger" testId="account-delete">
        <p className="text-sm text-text-muted">
          This permanently deletes your account, your virtual portfolios and your saved chats. It cannot be undone.
        </p>
        <form onSubmit={deleteAccount} className="space-y-4 max-w-md">
          <TextField
            label="Confirm with your password"
            type="password"
            autoComplete="current-password"
            value={deletePw}
            onChange={(e) => setDeletePw(e.target.value)}
          />
          <label className="flex items-start gap-2 text-sm text-text">
            <input
              type="checkbox"
              className="mt-1 accent-primary"
              checked={deleteOk}
              onChange={(e) => setDeleteOk(e.target.checked)}
            />
            I understand this cannot be undone.
          </label>
          {deleteMsg && <FormMessage kind="error">{deleteMsg}</FormMessage>}
          <Button tone="danger" disabled={busy === 'delete' || !deletePw || !deleteOk}>
            {busy === 'delete' ? 'Deleting…' : 'Delete my account'}
          </Button>
        </form>
      </Card>
    </div>
  );
};
