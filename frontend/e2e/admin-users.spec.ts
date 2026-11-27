/**
 * Admin console Users page on the isolated test API (`node e2e/run-auth-e2e.mjs admin-users`).
 * The launcher's seed creates the admin plus two demo customers.
 */
import { test, expect, Page } from '@playwright/test';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ADMIN_EMAIL = process.env.E2E_ADMIN_EMAIL || '';
const ADMIN_PASSWORD = process.env.E2E_ADMIN_PASSWORD || '';
const SHOTS = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..', 'docs', 'screenshots', 'admin-users');
const LEARNER = 'demo.learner@example.com';

test.skip(!ADMIN_PASSWORD, 'Run through e2e/run-auth-e2e.mjs');

test.beforeEach(async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem('regintel_theme', 'system'));
});

const shot = async (page: Page, name: string) => {
  fs.mkdirSync(SHOTS, { recursive: true });
  for (const scheme of ['light', 'dark'] as const) {
    await page.emulateMedia({ colorScheme: scheme });
    await page.waitForTimeout(200);
    await page.screenshot({ path: path.join(SHOTS, `${name}-${scheme}.png`) });
  }
  await page.emulateMedia({ colorScheme: 'light' });
};

const drawer = (page: Page) => page.getByTestId('user-drawer');

const confirmWith = async (page: Page, label: string) => {
  await expect(page.getByTestId('confirm-dialog')).toBeVisible();
  await page.getByTestId('confirm-button').click();
  await expect(page.getByTestId('user-notice')).toContainText(label);
};

test('admin manages users: search, role, disable, enable, delete; cannot act on self', async ({ page }) => {
  test.setTimeout(120000);
  await page.goto('/signin');
  await page.getByLabel('Email').fill(ADMIN_EMAIL);
  await page.getByLabel('Password', { exact: true }).fill(ADMIN_PASSWORD);
  await page.getByRole('button', { name: 'Sign in', exact: true }).click();
  await expect(page).toHaveURL(/\/admin$/);
  await expect(page.getByTestId('overview-users-count')).toContainText(/\d+ accounts/);

  await page.getByRole('button', { name: /Manage Users/ }).click();
  await expect(page.getByTestId('admin-users-page')).toBeVisible();
  // The database copy may hold real accounts: screenshots only ever show the example.com test accounts
  await page.getByTestId('users-search').fill('example.com');
  await expect(page.getByTestId('user-row')).toHaveCount(3);
  await shot(page, '01-users-list');

  await page.getByTestId('users-search').fill('learner');
  await expect(page.getByTestId('user-row')).toHaveCount(1);
  await page.getByTestId('user-row').first().click();
  await expect(drawer(page)).toContainText(LEARNER);
  await shot(page, '02-user-drawer');

  await drawer(page).getByRole('button', { name: 'Make admin' }).click();
  await confirmWith(page, 'Now an administrator.');
  await expect(drawer(page)).toContainText('Admin');
  await drawer(page).getByRole('button', { name: 'Remove admin role' }).click();
  await confirmWith(page, 'Admin role removed.');

  await drawer(page).getByRole('button', { name: 'Disable account' }).click();
  await confirmWith(page, 'Account disabled.');
  await expect(drawer(page)).toContainText('Disabled');
  await expect(page.getByTestId('user-activity')).toContainText('Account disabled');
  await shot(page, '03-user-disabled');
  await drawer(page).getByRole('button', { name: 'Enable account' }).click();
  await expect(page.getByTestId('user-notice')).toContainText('Account enabled.');

  await drawer(page).getByRole('button', { name: 'Delete account' }).click();
  await expect(page.getByTestId('confirm-button')).toBeDisabled();
  await page.getByTestId('confirm-input').fill(LEARNER);
  await shot(page, '04-confirm-delete');
  await page.getByTestId('confirm-button').click();
  await expect(drawer(page)).toHaveCount(0);
  await expect(page.getByText('Account deleted.')).toBeVisible();
  await expect(page.getByTestId('user-row')).toHaveCount(0);

  // Own account: no role, disable or delete actions
  await page.getByTestId('users-search').fill(ADMIN_EMAIL.split('@')[0]);
  await expect(page.getByTestId('user-row')).toHaveCount(1);
  await page.getByTestId('user-row').first().click();
  await expect(drawer(page)).toContainText('(you)');
  await expect(drawer(page).getByRole('button', { name: /Remove admin role|Disable account|Delete account/ })).toHaveCount(0);
  await shot(page, '05-own-account');
});
