/**
 * Real authentication client for /v1/auth. The refresh token is an httpOnly cookie the browser
 * sends automatically to /v1/auth; the access token is returned to the caller and kept in memory.
 */
import { authJson } from '../api/http';
import { AuthSession, CodePurpose, User } from './types';

const BASE = '/v1/auth';

const toUser = (u: any): User => ({
  id: u.id,
  email: u.email,
  displayName: u.display_name ?? null,
  role: u.role === 'ADMIN' ? 'ADMIN' : 'USER',
  emailVerified: Boolean(u.email_verified),
  createdAt: u.created_at ?? null,
});

const toSession = (data: any): AuthSession => ({
  user: toUser(data.user),
  accessToken: data.access_token,
  expiresAt: data.expires_at,
});

const post = <T = any>(path: string, body?: unknown) =>
  authJson<{ data: T }>(`${BASE}${path}`, {
    method: 'POST',
    body: body === undefined ? undefined : JSON.stringify(body),
  });

export interface CodeSentInfo {
  message: string;
  expiresInMinutes: number;
}

const toCodeSent = (data: any): CodeSentInfo => ({
  message: data.message,
  expiresInMinutes: data.expires_in_minutes ?? 10,
});

export const authClient = {
  async register(email: string, password: string, displayName?: string): Promise<CodeSentInfo> {
    const res = await post('/register', { email, password, display_name: displayName || null });
    return toCodeSent(res.data);
  },

  async verifyEmail(email: string, code: string): Promise<void> {
    await post('/verify-email', { email, code });
  },

  async resendCode(email: string, purpose: CodePurpose): Promise<CodeSentInfo> {
    const res = await post('/resend-code', { email, purpose });
    return toCodeSent(res.data);
  },

  async forgotPassword(email: string): Promise<CodeSentInfo> {
    const res = await post('/forgot-password', { email });
    return toCodeSent(res.data);
  },

  async verifyResetCode(email: string, code: string): Promise<string> {
    const res = await post<{ reset_token: string }>('/reset-password/verify', { email, code });
    return res.data.reset_token;
  },

  async resetPassword(resetToken: string, newPassword: string): Promise<void> {
    await post('/reset-password', { reset_token: resetToken, new_password: newPassword });
  },

  async login(email: string, password: string): Promise<AuthSession> {
    const res = await post('/login', { email, password });
    return toSession(res.data);
  },

  async refresh(): Promise<AuthSession> {
    const res = await post('/refresh');
    return toSession(res.data);
  },

  async logout(): Promise<void> {
    await post('/logout');
  },

  async me(): Promise<User> {
    const res = await authJson<{ data: { user: any } }>(`${BASE}/me`);
    return toUser(res.data.user);
  },

  async updateMe(displayName: string | null): Promise<User> {
    const res = await authJson<{ data: { user: any } }>(`${BASE}/me`, {
      method: 'PATCH',
      body: JSON.stringify({ display_name: displayName }),
    });
    return toUser(res.data.user);
  },

  async changePassword(currentPassword: string, newPassword: string): Promise<AuthSession> {
    const res = await post('/change-password', { current_password: currentPassword, new_password: newPassword });
    return toSession(res.data);
  },

  async deleteAccount(password: string): Promise<void> {
    await authJson(`${BASE}/me`, { method: 'DELETE', body: JSON.stringify({ password }) });
  },
};
