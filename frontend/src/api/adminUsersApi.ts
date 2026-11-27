/** Admin console: user management (/v1/admin/users). All calls carry the admin's access token. */
import { authJson } from './http';

export type Role = 'USER' | 'ADMIN';
export type StatusFilter = '' | 'active' | 'disabled' | 'unverified' | 'locked';

export interface AdminUser {
  id: string;
  email: string;
  display_name: string | null;
  role: Role;
  is_active: boolean;
  email_verified: boolean;
  locked: boolean;
  failed_login_count: number;
  created_at: string | null;
  last_login_at: string | null;
  portfolio_count: number;
  chat_count: number;
}

export interface AdminUserActivity {
  event: string;
  outcome: string;
  at: string | null;
  by: string | null;
  change: string | null;
}

export interface AdminUserDetail extends AdminUser {
  active_sessions: number;
  activity: AdminUserActivity[];
}

export interface AdminUserList {
  items: AdminUser[];
  total: number;
  summary: { total: number; admins: number; disabled: number; unverified: number };
}

const BASE = '/v1/admin/users';
type Envelope<T> = { data: T };

export const adminUsersApi = {
  async list(params: { q?: string; role?: Role | ''; status?: StatusFilter; limit?: number; offset?: number }) {
    const qs = new URLSearchParams();
    if (params.q) qs.set('q', params.q);
    if (params.role) qs.set('role', params.role);
    if (params.status) qs.set('status', params.status);
    qs.set('limit', String(params.limit ?? 50));
    qs.set('offset', String(params.offset ?? 0));
    return (await authJson<Envelope<AdminUserList>>(`${BASE}?${qs}`)).data;
  },
  async detail(id: string) {
    return (await authJson<Envelope<AdminUserDetail>>(`${BASE}/${encodeURIComponent(id)}`)).data;
  },
  async update(id: string, body: { role?: Role; is_active?: boolean }) {
    return (
      await authJson<Envelope<AdminUserDetail>>(`${BASE}/${encodeURIComponent(id)}`, {
        method: 'PATCH',
        body: JSON.stringify(body),
      })
    ).data;
  },
  async action(id: string, action: 'unlock' | 'sign-out' | 'verify-email' | 'send-code') {
    return (
      await authJson<Envelope<AdminUserDetail>>(`${BASE}/${encodeURIComponent(id)}/${action}`, { method: 'POST' })
    ).data;
  },
  async remove(id: string, confirmEmail: string) {
    return (
      await authJson<Envelope<{ deleted: boolean; removed: Record<string, number> }>>(
        `${BASE}/${encodeURIComponent(id)}`,
        { method: 'DELETE', body: JSON.stringify({ confirm_email: confirmEmail }) }
      )
    ).data;
  },
};
