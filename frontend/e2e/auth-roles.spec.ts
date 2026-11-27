/**
 * Real authentication flows in the browser (AUTH-4).
 *
 * Needs the isolated test API: run `npm run test:auth-e2e` (e2e/run-auth-e2e.mjs). Codes are read
 * from the file email backend's folder; the admin password is random per run and only in memory.
 */
import { test, expect, Page } from '@playwright/test';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const MAIL_DIR = process.env.E2E_MAIL_DIR || '';
const ADMIN_EMAIL = process.env.E2E_ADMIN_EMAIL || '';
const ADMIN_PASSWORD = process.env.E2E_ADMIN_PASSWORD || '';
const SHOTS = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..', 'docs', 'screenshots', 'auth-4');

const stamp = Date.now();
const email = `reader.${stamp}@example.com`;
const password = 'Harbour-Lantern-42';
const newPassword = 'Quiet-Meadow-Orbit-7';

test.skip(!MAIL_DIR || !ADMIN_PASSWORD, 'Run through e2e/run-auth-e2e.mjs');
test.describe.configure({ mode: 'serial' });

// Follow the emulated colour scheme so each screenshot can be taken in light and dark
test.beforeEach(async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem('regintel_theme', 'system'));
});

const mailsTo = (to: string) =>
  fs
    .readdirSync(MAIL_DIR)
    .filter((f) => f.endsWith('.json'))
    .sort()
    .map((f) => JSON.parse(fs.readFileSync(path.join(MAIL_DIR, f), 'utf-8')))
    .filter((m) => m.to === to);

/** The newest code sent to an address after `after` earlier emails, waiting for the background send. */
const latestCode = async (to: string, after = 0): Promise<string> => {
  for (let i = 0; i < 40; i++) {
    const mails = mailsTo(to);
    if (mails.length > after) {
      const match = /\b(\d{6})\b/.exec(mails[mails.length - 1].text);
      if (match) return match[1];
    }
    await new Promise((r) => setTimeout(r, 250));
  }
  throw new Error('No code email arrived');
};

/** Light and dark screenshots at 1440x900, scale factor 1. */
const shot = async (page: Page, name: string) => {
  fs.mkdirSync(SHOTS, { recursive: true });
  for (const scheme of ['light', 'dark'] as const) {
    await page.emulateMedia({ colorScheme: scheme });
    await page.waitForTimeout(200);
    await page.screenshot({ path: path.join(SHOTS, `${name}-${scheme}.png`) });
  }
  await page.emulateMedia({ colorScheme: 'light' });
};

const typeCode = async (page: Page, code: string) => {
  await page.getByTestId('code-digit-0').click();
  await page.keyboard.type(code);
};

const signIn = async (page: Page, who: string, pw: string) => {
  await page.goto('/signin');
  await page.getByLabel('Email').fill(who);
  await page.getByLabel('Password', { exact: true }).fill(pw);
  await page.getByRole('button', { name: 'Sign in', exact: true }).click();
};

test('sign up, confirm the email with a code, sign in, survive a reload, sign out', async ({ page }) => {
  await page.goto('/signin');
  await expect(page.getByTestId('signin-page')).toBeVisible();
  await shot(page, '01-signin');

  await page.getByRole('button', { name: 'Create an account' }).click();
  await expect(page).toHaveURL(/\/signup$/);
  await page.getByLabel('Display name (optional)').fill('Test Reader');
  await page.getByLabel('Email').fill(email);
  await page.getByLabel('Password', { exact: true }).fill('short');
  await shot(page, '02-signup-policy');
  await page.getByLabel('Password', { exact: true }).fill(password);
  await page.getByRole('button', { name: 'Create account' }).click();

  await expect(page).toHaveURL(/\/verify-email$/);
  await expect(page.getByTestId('masked-email')).toContainText("@example.com");
  await expect(page.getByTestId('masked-email')).not.toContainText(`reader.${stamp}`);
  await expect(page.getByTestId('resend-countdown')).toBeVisible();
  await shot(page, '03-verify-code');

  const code = await latestCode(email);
  const wrong = code === '000000' ? '111111' : '000000';
  await typeCode(page, wrong);
  await expect(page.getByText('That code is not valid or has expired.')).toBeVisible();
  await shot(page, '04-verify-wrong-code');

  // Clear the boxes and enter the real code: the sixth digit submits by itself
  await page.getByTestId('code-digit-5').click();
  for (let i = 0; i < 6; i++) await page.keyboard.press('Backspace');
  await typeCode(page, code);
  await expect(page.getByTestId('verify-done')).toBeVisible();
  await shot(page, '05-verify-done');

  await page.getByRole('button', { name: 'Sign in' }).click();
  await expect(page).toHaveURL(/\/signin$/);
  await expect(page.getByLabel('Email')).toHaveValue(email);
  await page.getByLabel('Password', { exact: true }).fill(password);
  await page.getByRole('button', { name: 'Sign in', exact: true }).click();
  await expect(page).toHaveURL(/localhost:\d+\/$/);
  await expect(page.getByTestId('avatar-menu-button')).toBeVisible();

  // The access token lives in memory only; the refresh cookie restores the session
  const stored = await page.evaluate(() => JSON.stringify({ ...localStorage }) + JSON.stringify({ ...sessionStorage }));
  expect(stored).not.toMatch(/eyJ[A-Za-z0-9_-]+\./);
  await page.reload();
  await expect(page.getByTestId('avatar-menu-button')).toBeVisible();

  await page.getByTestId('avatar-menu-button').click();
  await expect(page.getByTestId('avatar-menu')).toContainText('Account');
  await expect(page.getByTestId('admin-console-link')).toHaveCount(0);
  await shot(page, '06-avatar-menu-customer');
  await page.getByTestId('sign-out').click();
  await expect(page.getByTestId('header-sign-in')).toBeVisible();
  await page.reload();
  await expect(page.getByTestId('header-sign-in')).toBeVisible();
});

test('a customer cannot open the admin console and sees no admin links', async ({ page }) => {
  await signIn(page, email, password);
  await expect(page.getByTestId('avatar-menu-button')).toBeVisible();
  await page.goto('/admin/review');
  await expect(page.getByTestId('no-access-page')).toBeVisible();
  expect(await page.content()).not.toContain('Admin console');
  await shot(page, '07-no-access');

  // The API agrees: an admin route answers 403 for this account
  const status = await page.evaluate(async () => {
    const refresh = await fetch('/v1/auth/refresh', {
      method: 'POST',
      headers: { 'X-Requested-With': 'XMLHttpRequest' },
    });
    const token = (await refresh.json()).data.access_token;
    const res = await fetch('/v1/admin/coverage', { headers: { Authorization: `Bearer ${token}` } });
    return res.status;
  });
  expect(status).toBe(403);
});

test('account page: change the display name', async ({ page }) => {
  await signIn(page, email, password);
  await expect(page.getByTestId('avatar-menu-button')).toBeVisible();
  await page.getByTestId('avatar-menu-button').click();
  await page.getByRole('menuitem', { name: 'Account' }).click();
  await expect(page.getByTestId('account-page')).toBeVisible();
  await page.getByLabel('Display name').fill('Renamed Reader');
  await page.getByRole('button', { name: 'Save name' }).click();
  await expect(page.getByText('Display name saved.')).toBeVisible();
  await shot(page, '08-account');
});

test('forgot password: code, new password works and the old one does not', async ({ page }) => {
  await page.goto('/signin');
  await page.getByLabel('Email').fill(email);
  await page.getByRole('button', { name: 'Forgot password?' }).click();
  await expect(page).toHaveURL(/\/forgot-password$/);
  await expect(page.getByLabel('Email')).toHaveValue(email);
  await shot(page, '09-forgot-email');

  const before = mailsTo(email).length;
  await page.getByRole('button', { name: 'Send reset code' }).click();
  await expect(page.getByTestId('masked-email')).toBeVisible();
  await shot(page, '10-reset-code');
  await typeCode(page, await latestCode(email, before));

  await expect(page.getByLabel('New password', { exact: true })).toBeVisible();
  await page.getByLabel('New password', { exact: true }).fill(newPassword);
  await page.getByLabel('Confirm new password').fill(newPassword);
  await shot(page, '11-reset-new-password');
  await page.getByRole('button', { name: 'Save new password' }).click();
  await expect(page.getByTestId('reset-done')).toBeVisible();
  await shot(page, '12-reset-done');

  await signIn(page, email, password);
  await expect(page.getByRole('alert').or(page.getByText(/incorrect|not match|invalid/i)).first()).toBeVisible();
  await expect(page.getByTestId('signin-page')).toBeVisible();
  await shot(page, '13-signin-wrong-password');

  await signIn(page, email, newPassword);
  await expect(page.getByTestId('avatar-menu-button')).toBeVisible();
});

test('signed out: Portfolio asks to sign in and returns there; AI features show a prompt', async ({ page }) => {
  await page.goto('/terms');
  await expect(page.getByTestId('sign-in-prompt')).toBeVisible();
  await shot(page, '14-terms-sign-in-prompt');

  await page.goto('/portfolio');
  await expect(page).toHaveURL(/\/signin\?returnTo=%2Fportfolio$/);
  await page.getByLabel('Email').fill(email);
  await page.getByLabel('Password', { exact: true }).fill(newPassword);
  await page.getByRole('button', { name: 'Sign in', exact: true }).click();
  await expect(page).toHaveURL(/\/portfolio$/);
});

test('the admin signs in and reaches the console', async ({ page }) => {
  await signIn(page, ADMIN_EMAIL, ADMIN_PASSWORD);
  await expect(page).toHaveURL(/\/admin$/);
  await expect(page.getByTestId('no-access-page')).toHaveCount(0);
  await shot(page, '15-admin-console');

  await page.goto('/markets');
  await page.getByTestId('avatar-menu-button').click();
  await expect(page.getByTestId('admin-console-link')).toBeVisible();
  await shot(page, '16-avatar-menu-admin');
});
