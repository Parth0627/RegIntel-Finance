import React, { useCallback, useEffect, useState } from 'react';
import { createPortal } from 'react-dom';
import {
  Users as UsersIcon,
  Search,
  RefreshCw,
  X,
  ShieldCheck,
  ShieldOff,
  Unlock,
  LogOut,
  MailCheck,
  Send,
  Trash2,
  UserX,
  UserCheck,
} from 'lucide-react';
import { useAuth } from '../../auth/AuthContext';
import { ApiError } from '../../api/http';
import {
  adminUsersApi,
  AdminUser,
  AdminUserDetail,
  AdminUserList,
  Role,
  StatusFilter,
} from '../../api/adminUsersApi';

const PAGE = 50;

const fmt = (iso: string | null) =>
  iso ? new Date(iso).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' }) : '—';

const errorText = (err: unknown) =>
  err instanceof ApiError ? err.message : 'Could not reach the server. Try again.';

const EVENT_LABELS: Record<string, string> = {
  LOGIN: 'Signed in',
  LOGOUT: 'Signed out',
  REGISTER: 'Signed up',
  REFRESH: 'Session refreshed',
  VERIFY_EMAIL: 'Email confirmed',
  PASSWORD_CHANGE: 'Password changed',
  PASSWORD_RESET: 'Password reset',
  ADMIN_ROLE_CHANGE: 'Role changed',
  ADMIN_DISABLE: 'Account disabled',
  ADMIN_ENABLE: 'Account enabled',
  ADMIN_UNLOCK: 'Sign-in lock cleared',
  ADMIN_SIGN_OUT: 'Signed out everywhere',
  ADMIN_VERIFY_EMAIL: 'Email marked verified',
  ADMIN_SEND_CODE: 'Verification code sent',
};

const Badge: React.FC<{ tone: 'ok' | 'warn' | 'danger' | 'primary' | 'muted'; children: React.ReactNode }> = ({
  tone,
  children,
}) => {
  const cls = {
    ok: 'bg-success-soft text-success border-success/30',
    warn: 'bg-warning-soft text-warning border-warning/30',
    danger: 'bg-danger-soft text-danger border-danger/30',
    primary: 'bg-primary-soft text-primary border-primary/30',
    muted: 'bg-surface text-text-muted border-border',
  }[tone];
  return <span className={`inline-flex items-center px-2 py-0.5 rounded-full border text-[12px] font-medium ${cls}`}>{children}</span>;
};

const StatusBadges: React.FC<{ u: AdminUser }> = ({ u }) => (
  <div className="flex flex-wrap gap-1">
    {u.is_active ? <Badge tone="ok">Active</Badge> : <Badge tone="danger">Disabled</Badge>}
    {!u.email_verified && <Badge tone="warn">Unverified</Badge>}
    {u.locked && <Badge tone="warn">Locked</Badge>}
  </div>
);

interface Confirm {
  title: string;
  body: string;
  confirmLabel: string;
  danger?: boolean;
  typeToConfirm?: string;
  run: (typed: string) => Promise<void>;
}

export const AdminUsersPage: React.FC = () => {
  const { user: me } = useAuth();
  const [query, setQuery] = useState('');
  const [role, setRole] = useState<Role | ''>('');
  const [status, setStatus] = useState<StatusFilter>('');
  const [offset, setOffset] = useState(0);
  const [list, setList] = useState<AdminUserList | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selected, setSelected] = useState<AdminUserDetail | null>(null);
  const [notice, setNotice] = useState<{ kind: 'ok' | 'error'; text: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const [confirm, setConfirm] = useState<Confirm | null>(null);
  const [typed, setTyped] = useState('');

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setList(await adminUsersApi.list({ q: query.trim(), role, status, limit: PAGE, offset }));
    } catch (err) {
      setError(errorText(err));
    } finally {
      setLoading(false);
    }
  }, [query, role, status, offset]);

  useEffect(() => {
    const t = setTimeout(load, 250);
    return () => clearTimeout(t);
  }, [load]);

  const open = async (id: string) => {
    setNotice(null);
    try {
      setSelected(await adminUsersApi.detail(id));
    } catch (err) {
      setNotice({ kind: 'error', text: errorText(err) });
    }
  };

  const act = async (label: string, fn: () => Promise<AdminUserDetail | void>) => {
    setBusy(true);
    setNotice(null);
    try {
      const updated = await fn();
      if (updated) setSelected(updated);
      setNotice({ kind: 'ok', text: label });
      await load();
    } catch (err) {
      setNotice({ kind: 'error', text: errorText(err) });
    } finally {
      setBusy(false);
    }
  };

  const ask = (c: Confirm) => {
    setTyped('');
    setConfirm(c);
  };

  const isMe = selected?.id === me?.id;
  const summary = list?.summary;

  return (
    <div className="w-full max-w-content mx-auto px-gutter py-4 space-y-4" data-testid="admin-users-page">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-text">Users</h1>
          <p className="text-sm text-text-muted mt-1">
            Accounts, roles and access. Every change is recorded in the user&apos;s activity.
          </p>
        </div>
        <button
          type="button"
          onClick={load}
          className="h-9 px-3 rounded-control border border-border bg-surface hover:bg-surface-raised text-sm text-text flex items-center gap-1.5"
        >
          <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
          Refresh
        </button>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        {[
          ['Accounts', summary?.total, ''],
          ['Administrators', summary?.admins, 'ADMIN'],
          ['Unverified', summary?.unverified, 'unverified'],
          ['Disabled', summary?.disabled, 'disabled'],
        ].map(([label, value, filter]) => (
          <button
            key={label as string}
            type="button"
            onClick={() => {
              setOffset(0);
              if (filter === 'ADMIN') {
                setRole('ADMIN');
                setStatus('');
              } else {
                setRole('');
                setStatus(filter as StatusFilter);
              }
            }}
            className="text-left p-4 rounded-card border border-border bg-surface hover:bg-surface-raised transition-colors"
          >
            <div className="text-[12px] uppercase tracking-wide text-text-muted">{label}</div>
            <div className="text-2xl font-semibold text-text mt-1" data-testid={`users-count-${label}`}>
              {value ?? '—'}
            </div>
          </button>
        ))}
      </div>

      <div className="flex flex-wrap items-center gap-2">
        <label className="relative flex-1 min-w-[220px]">
          <span className="sr-only">Search users</span>
          <Search className="w-4 h-4 text-text-muted absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            value={query}
            onChange={(e) => {
              setOffset(0);
              setQuery(e.target.value);
            }}
            placeholder="Search by email or name"
            className="w-full h-10 pl-9 pr-3 rounded-control border border-border bg-surface text-sm text-text placeholder:text-text-subtle"
            data-testid="users-search"
          />
        </label>
        <select
          aria-label="Role"
          value={role}
          onChange={(e) => {
            setOffset(0);
            setRole(e.target.value as Role | '');
          }}
          className="h-10 px-3 rounded-control border border-border bg-surface text-sm text-text"
        >
          <option value="">All roles</option>
          <option value="ADMIN">Administrators</option>
          <option value="USER">Customers</option>
        </select>
        <select
          aria-label="Status"
          value={status}
          onChange={(e) => {
            setOffset(0);
            setStatus(e.target.value as StatusFilter);
          }}
          className="h-10 px-3 rounded-control border border-border bg-surface text-sm text-text"
        >
          <option value="">Any status</option>
          <option value="active">Active</option>
          <option value="disabled">Disabled</option>
          <option value="unverified">Unverified</option>
          <option value="locked">Locked</option>
        </select>
      </div>

      {error && <div className="p-3 rounded border border-danger/30 bg-danger-soft text-danger text-sm">{error}</div>}
      {notice && !selected && (
        <div
          className={`p-3 rounded border text-sm ${
            notice.kind === 'ok' ? 'border-success/30 bg-success-soft text-success' : 'border-danger/30 bg-danger-soft text-danger'
          }`}
          role="status"
        >
          {notice.text}
        </div>
      )}

      <div className="rounded-card border border-border bg-surface overflow-x-auto">
        <table className="w-full text-sm" data-testid="users-table">
          <thead>
            <tr className="text-left text-[12px] uppercase tracking-wide text-text-muted border-b border-border">
              <th className="px-4 py-3 font-medium">Account</th>
              <th className="px-4 py-3 font-medium">Role</th>
              <th className="px-4 py-3 font-medium">Status</th>
              <th className="px-4 py-3 font-medium">Last sign-in</th>
              <th className="px-4 py-3 font-medium">Joined</th>
              <th className="px-4 py-3 font-medium text-right">Portfolios</th>
              <th className="px-4 py-3 font-medium text-right">Chats</th>
            </tr>
          </thead>
          <tbody>
            {list?.items.map((u) => (
              <tr
                key={u.id}
                onClick={() => open(u.id)}
                className="border-b border-border last:border-0 hover:bg-surface-raised cursor-pointer"
                data-testid="user-row"
              >
                <td className="px-4 py-3">
                  <button type="button" className="text-left" onClick={() => open(u.id)}>
                    <div className="font-medium text-text">{u.display_name || u.email.split('@')[0]}</div>
                    <div className="text-[13px] text-text-muted">{u.email}</div>
                  </button>
                </td>
                <td className="px-4 py-3">
                  {u.role === 'ADMIN' ? <Badge tone="primary">Admin</Badge> : <Badge tone="muted">Customer</Badge>}
                </td>
                <td className="px-4 py-3">
                  <StatusBadges u={u} />
                </td>
                <td className="px-4 py-3 text-text-muted whitespace-nowrap">{fmt(u.last_login_at)}</td>
                <td className="px-4 py-3 text-text-muted whitespace-nowrap">{fmt(u.created_at)}</td>
                <td className="px-4 py-3 text-right tabular-nums">{u.portfolio_count}</td>
                <td className="px-4 py-3 text-right tabular-nums">{u.chat_count}</td>
              </tr>
            ))}
            {!loading && list && list.items.length === 0 && (
              <tr>
                <td colSpan={7} className="px-4 py-10 text-center text-text-muted">
                  <UsersIcon className="w-6 h-6 mx-auto mb-2 opacity-60" />
                  No accounts match these filters.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      {list && list.total > PAGE && (
        <div className="flex items-center justify-between text-sm text-text-muted">
          <span>
            {offset + 1}–{Math.min(offset + PAGE, list.total)} of {list.total}
          </span>
          <div className="flex gap-2">
            <button
              type="button"
              disabled={offset === 0}
              onClick={() => setOffset(Math.max(0, offset - PAGE))}
              className="h-9 px-3 rounded-control border border-border disabled:opacity-50"
            >
              Previous
            </button>
            <button
              type="button"
              disabled={offset + PAGE >= list.total}
              onClick={() => setOffset(offset + PAGE)}
              className="h-9 px-3 rounded-control border border-border disabled:opacity-50"
            >
              Next
            </button>
          </div>
        </div>
      )}

      {/* Detail drawer and confirmation dialog render on <body>, so they cover the whole window */}
      {selected && createPortal(
        <div className="fixed inset-0 z-[90] flex justify-end" role="dialog" aria-modal="true" aria-label="User details">
          <button type="button" aria-label="Close" className="absolute inset-0 bg-black/40" onClick={() => setSelected(null)} />
          <aside className="relative w-full max-w-md h-full overflow-y-auto bg-bg border-l border-border p-5 space-y-5" data-testid="user-drawer">
            <div className="flex items-start justify-between gap-3">
              <div className="min-w-0">
                <h2 className="text-lg font-semibold text-text truncate">
                  {selected.display_name || selected.email.split('@')[0]}
                  {isMe && <span className="ml-2 text-sm font-normal text-text-muted">(you)</span>}
                </h2>
                <div className="text-sm text-text-muted truncate">{selected.email}</div>
                <div className="flex flex-wrap gap-1 mt-2">
                  {selected.role === 'ADMIN' ? <Badge tone="primary">Admin</Badge> : <Badge tone="muted">Customer</Badge>}
                  <StatusBadges u={selected} />
                </div>
              </div>
              <button
                type="button"
                onClick={() => setSelected(null)}
                className="w-9 h-9 rounded-full border border-border flex items-center justify-center text-text-muted hover:text-text"
                aria-label="Close details"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <dl className="grid grid-cols-2 gap-3 text-sm">
              {[
                ['Joined', fmt(selected.created_at)],
                ['Last sign-in', fmt(selected.last_login_at)],
                ['Active sessions', String(selected.active_sessions)],
                ['Failed sign-ins', String(selected.failed_login_count)],
                ['Portfolios', String(selected.portfolio_count)],
                ['Chats', String(selected.chat_count)],
              ].map(([k, v]) => (
                <div key={k} className="p-3 rounded border border-border bg-surface">
                  <dt className="text-[12px] text-text-muted">{k}</dt>
                  <dd className="text-text font-medium mt-0.5">{v}</dd>
                </div>
              ))}
            </dl>

            {notice && (
              <div
                className={`p-3 rounded border text-sm ${
                  notice.kind === 'ok' ? 'border-success/30 bg-success-soft text-success' : 'border-danger/30 bg-danger-soft text-danger'
                }`}
                role="status"
                data-testid="user-notice"
              >
                {notice.text}
              </div>
            )}

            <section className="space-y-2">
              <h3 className="text-[12px] uppercase tracking-wide text-text-muted">Actions</h3>
              {isMe && (
                <p className="text-[13px] text-text-muted">
                  You can&apos;t change your own role, disable or delete yourself here. Use the Account page for your own
                  details.
                </p>
              )}
              <div className="grid gap-2">
                {!isMe &&
                  (selected.role === 'ADMIN' ? (
                    <ActionButton
                      icon={ShieldOff}
                      label="Remove admin role"
                      disabled={busy}
                      onClick={() =>
                        ask({
                          title: 'Remove admin role?',
                          body: `${selected.email} becomes a customer and loses the admin console straight away.`,
                          confirmLabel: 'Make customer',
                          run: async () => act('Admin role removed.', () => adminUsersApi.update(selected.id, { role: 'USER' })),
                        })
                      }
                    />
                  ) : (
                    <ActionButton
                      icon={ShieldCheck}
                      label="Make admin"
                      disabled={busy}
                      onClick={() =>
                        ask({
                          title: 'Make this account an admin?',
                          body: `${selected.email} gets full access to the admin console, including other users. They need to sign in again.`,
                          confirmLabel: 'Make admin',
                          run: async () => act('Now an administrator.', () => adminUsersApi.update(selected.id, { role: 'ADMIN' })),
                        })
                      }
                    />
                  ))}
                {!isMe &&
                  (selected.is_active ? (
                    <ActionButton
                      icon={UserX}
                      label="Disable account"
                      disabled={busy}
                      onClick={() =>
                        ask({
                          title: 'Disable this account?',
                          body: `${selected.email} is signed out everywhere and can't sign in until you enable the account again. Their data is kept.`,
                          confirmLabel: 'Disable',
                          danger: true,
                          run: async () => act('Account disabled.', () => adminUsersApi.update(selected.id, { is_active: false })),
                        })
                      }
                    />
                  ) : (
                    <ActionButton
                      icon={UserCheck}
                      label="Enable account"
                      disabled={busy}
                      onClick={() => act('Account enabled.', () => adminUsersApi.update(selected.id, { is_active: true }))}
                    />
                  ))}
                {selected.locked && (
                  <ActionButton
                    icon={Unlock}
                    label="Clear sign-in lock"
                    disabled={busy}
                    onClick={() => act('Sign-in lock cleared.', () => adminUsersApi.action(selected.id, 'unlock'))}
                  />
                )}
                {!selected.email_verified && (
                  <>
                    <ActionButton
                      icon={Send}
                      label="Send a new verification code"
                      disabled={busy}
                      onClick={() => act('Verification code sent.', () => adminUsersApi.action(selected.id, 'send-code'))}
                    />
                    <ActionButton
                      icon={MailCheck}
                      label="Mark email as verified"
                      disabled={busy}
                      onClick={() =>
                        ask({
                          title: 'Mark the email as verified?',
                          body: `Only do this if you know ${selected.email} belongs to this person. They can then sign in without a code.`,
                          confirmLabel: 'Mark verified',
                          run: async () => act('Email marked as verified.', () => adminUsersApi.action(selected.id, 'verify-email')),
                        })
                      }
                    />
                  </>
                )}
                <ActionButton
                  icon={LogOut}
                  label="Sign out everywhere"
                  disabled={busy || selected.active_sessions === 0}
                  onClick={() =>
                    ask({
                      title: 'Sign out everywhere?',
                      body: `All of ${selected.email}'s sessions end. They can sign in again.`,
                      confirmLabel: 'Sign out',
                      run: async () => act('All sessions ended.', () => adminUsersApi.action(selected.id, 'sign-out')),
                    })
                  }
                />
                {!isMe && (
                  <ActionButton
                    icon={Trash2}
                    label="Delete account"
                    danger
                    disabled={busy}
                    onClick={() =>
                      ask({
                        title: 'Delete this account permanently?',
                        body: `This deletes ${selected.email} and everything they own: ${selected.portfolio_count} portfolio(s), ${selected.chat_count} chat(s), orders, ledger and debriefs. It cannot be undone.`,
                        confirmLabel: 'Delete permanently',
                        danger: true,
                        typeToConfirm: selected.email,
                        run: async (t) =>
                          act('Account deleted.', async () => {
                            await adminUsersApi.remove(selected.id, t);
                            setSelected(null);
                          }),
                      })
                    }
                  />
                )}
              </div>
            </section>

            <section className="space-y-2">
              <h3 className="text-[12px] uppercase tracking-wide text-text-muted">Recent activity</h3>
              {selected.activity.length === 0 ? (
                <p className="text-sm text-text-muted">No activity recorded yet.</p>
              ) : (
                <ul className="space-y-2" data-testid="user-activity">
                  {selected.activity.map((a, i) => (
                    <li key={i} className="p-3 rounded border border-border bg-surface text-sm">
                      <div className="flex justify-between gap-2">
                        <span className="text-text font-medium">
                          {EVENT_LABELS[a.event] || a.event}
                          {a.outcome !== 'OK' && <span className="text-text-muted font-normal"> ({a.outcome.toLowerCase().replace(/_/g, ' ')})</span>}
                        </span>
                        <span className="text-text-muted whitespace-nowrap">{fmt(a.at)}</span>
                      </div>
                      {(a.change || a.by) && (
                        <div className="text-[13px] text-text-muted mt-0.5">
                          {a.change}
                          {a.by && ` · by ${a.by}`}
                        </div>
                      )}
                    </li>
                  ))}
                </ul>
              )}
            </section>
          </aside>
        </div>,
        document.body
      )}

      {confirm && createPortal(
        <div className="fixed inset-0 z-[100] flex items-center justify-center p-4" role="alertdialog" aria-modal="true" aria-labelledby="confirm-title">
          <div className="absolute inset-0 bg-black/50" onClick={() => setConfirm(null)} />
          <div className="relative w-full max-w-md rounded-card border border-border bg-bg p-5 space-y-4" data-testid="confirm-dialog">
            <h2 id="confirm-title" className="text-lg font-semibold text-text">
              {confirm.title}
            </h2>
            <p className="text-sm text-text-muted">{confirm.body}</p>
            {confirm.typeToConfirm && (
              <label className="block text-sm text-text space-y-1">
                <span>
                  Type <strong>{confirm.typeToConfirm}</strong> to confirm
                </span>
                <input
                  value={typed}
                  onChange={(e) => setTyped(e.target.value)}
                  className="w-full h-10 px-3 rounded-control border border-border bg-surface text-text"
                  data-testid="confirm-input"
                  autoFocus
                />
              </label>
            )}
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setConfirm(null)}
                className="h-10 px-4 rounded-control border border-border text-text hover:bg-surface-raised"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={
                  busy || (!!confirm.typeToConfirm && typed.trim().toLowerCase() !== confirm.typeToConfirm.toLowerCase())
                }
                onClick={async () => {
                  const c = confirm;
                  setConfirm(null);
                  await c.run(typed.trim());
                }}
                className={`h-10 px-4 rounded-control font-medium disabled:opacity-50 ${
                  confirm.danger ? 'bg-danger text-white hover:opacity-90' : 'bg-primary text-primary-contrast hover:bg-primary-hover'
                }`}
                data-testid="confirm-button"
              >
                {confirm.confirmLabel}
              </button>
            </div>
          </div>
        </div>,
        document.body
      )}
    </div>
  );
};

const ActionButton: React.FC<{
  icon: React.ComponentType<{ className?: string }>;
  label: string;
  onClick: () => void;
  disabled?: boolean;
  danger?: boolean;
}> = ({ icon: Icon, label, onClick, disabled, danger }) => (
  <button
    type="button"
    onClick={onClick}
    disabled={disabled}
    className={`h-10 px-3 rounded-control border text-sm flex items-center gap-2 text-left disabled:opacity-50 ${
      danger ? 'border-danger/40 text-danger hover:bg-danger-soft' : 'border-border text-text hover:bg-surface-raised'
    }`}
  >
    <Icon className="w-4 h-4" />
    {label}
  </button>
);

