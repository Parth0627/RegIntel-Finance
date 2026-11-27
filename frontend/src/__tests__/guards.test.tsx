import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { App } from '../App';
import { setAccessToken } from '../api/http';

type Who = 'nobody' | 'USER' | 'ADMIN';

const json = (status: number, body: unknown) =>
  new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });

/** Fake API: /v1/auth/refresh restores the given account; every other call answers with empty data. */
const stubApi = (who: Who) => {
  const calls: string[] = [];
  vi.stubGlobal(
    'fetch',
    vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      calls.push(url);
      if (url.endsWith('/v1/auth/refresh')) {
        if (who === 'nobody') return json(401, { status: 'error', error_code: 'INVALID_REFRESH', message: 'no' });
        return json(200, {
          status: 'success',
          data: {
            access_token: 'test-access',
            expires_at: new Date(Date.now() + 15 * 60_000).toISOString(),
            user: { id: 'u1', email: 'reader@example.com', display_name: 'Reader', role: who, email_verified: true },
          },
        });
      }
      return json(200, { status: 'success', data: null });
    })
  );
  return calls;
};

const at = (path: string) => window.history.replaceState({}, '', path);

beforeEach(() => {
  setAccessToken(null);
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe('route guards', () => {
  it('sends a signed-out visitor from /portfolio to sign in with returnTo', async () => {
    stubApi('nobody');
    at('/portfolio');
    render(<App />);
    await screen.findByTestId('signin-page');
    expect(window.location.pathname).toBe('/signin');
    expect(new URLSearchParams(window.location.search).get('returnTo')).toBe('/portfolio');
  });

  it('sends a signed-out visitor from /admin/review to sign in', async () => {
    stubApi('nobody');
    at('/admin/review');
    render(<App />);
    await screen.findByTestId('signin-page');
    expect(new URLSearchParams(window.location.search).get('returnTo')).toBe('/admin/review');
  });

  it('redirects the old /login address to /signin', async () => {
    stubApi('nobody');
    at('/login');
    render(<App />);
    await screen.findByTestId('signin-page');
    expect(window.location.pathname).toBe('/signin');
  });

  it('shows a customer the no-access page on /admin, with no admin links', async () => {
    stubApi('USER');
    at('/admin');
    const { container } = render(<App />);
    await screen.findByTestId('no-access-page');
    expect(container.innerHTML).not.toContain('Admin console');
    expect(container.querySelector('[data-testid="admin-console-link"]')).toBeNull();
  });

  it('lets an admin into the console', async () => {
    stubApi('ADMIN');
    at('/admin/users');
    render(<App />);
    await waitFor(() => expect(screen.queryByTestId('auth-loading')).toBeNull());
    expect(screen.queryByTestId('no-access-page')).toBeNull();
    expect(screen.queryByTestId('signin-page')).toBeNull();
  });
});

describe('header', () => {
  it('shows Sign in when signed out', async () => {
    stubApi('nobody');
    at('/markets');
    render(<App />);
    expect(await screen.findByTestId('header-sign-in')).toBeTruthy();
    expect(screen.queryByTestId('avatar-menu-button')).toBeNull();
  });

  it('customer menu has Account and Sign out but no Admin console', async () => {
    stubApi('USER');
    at('/markets');
    render(<App />);
    fireEvent.click(await screen.findByTestId('avatar-menu-button'));
    const menu = screen.getByTestId('avatar-menu');
    expect(menu.textContent).toContain('Account');
    expect(menu.textContent).toContain('Sign out');
    expect(menu.textContent).not.toContain('Admin console');
  });

  it('admin menu adds Admin console', async () => {
    stubApi('ADMIN');
    at('/markets');
    render(<App />);
    fireEvent.click(await screen.findByTestId('avatar-menu-button'));
    expect(screen.getByTestId('admin-console-link')).toBeTruthy();
  });
});

describe('AI features when signed out', () => {
  it('Terms chat shows the sign-in prompt and never calls the chat API', async () => {
    const calls = stubApi('nobody');
    at('/terms');
    render(<App />);
    expect(await screen.findByTestId('sign-in-prompt')).toBeTruthy();
    expect(calls.some((u) => u.includes('/terms/chat'))).toBe(false);
  });
});
