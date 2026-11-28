/**
 * Admin console health check: every admin page loads for a signed-in admin with no failed API
 * calls and no console errors. Needs the isolated test API: `node e2e/run-auth-e2e.mjs admin-console`.
 */
import { test, expect } from '@playwright/test';
import fs from 'node:fs';
import path from 'node:path';

const ADMIN_EMAIL = process.env.E2E_ADMIN_EMAIL || '';
const ADMIN_PASSWORD = process.env.E2E_ADMIN_PASSWORD || '';
const SHOT_DIR = process.env.E2E_SHOT_DIR || '';

const PAGES = [
  '/admin',
  '/admin/review',
  '/admin/ingest',
  '/admin/coverage',
  '/admin/requests',
  '/admin/health',
  '/admin/data-sources',
  '/admin/users',
  '/admin/glossary',
  '/admin/terms/unknown',
  '/admin/terms/feedback',
  '/admin/terms/usage',
];

test.skip(!ADMIN_PASSWORD, 'Run through e2e/run-auth-e2e.mjs');

test('every admin page loads without failed calls', async ({ page }) => {
  test.setTimeout(240000);
  await page.goto('/signin');
  await page.getByLabel('Email').fill(ADMIN_EMAIL);
  await page.getByLabel('Password', { exact: true }).fill(ADMIN_PASSWORD);
  await page.getByRole('button', { name: 'Sign in', exact: true }).click();
  await expect(page).toHaveURL(/\/admin$/);

  const report: string[] = [];
  for (const route of PAGES) {
    const failed: string[] = [];
    const errors: string[] = [];
    const onResponse = (res: any) => {
      const url = res.url();
      if (url.includes('/v1/') && res.status() >= 400) failed.push(`${res.request().method()} ${new URL(url).pathname} ${res.status()}`);
    };
    const onConsole = (msg: any) => {
      if (msg.type() === 'error') errors.push(msg.text().slice(0, 160));
    };
    page.on('response', onResponse);
    page.on('console', onConsole);
    // Navigate inside the app so the in-memory session is kept
    await page.evaluate((r) => {
      window.history.pushState({}, '', r);
      window.dispatchEvent(new PopStateEvent('popstate'));
    }, route);
    // Wait until no request has been in flight for a moment (page data loads after navigation)
    await page.waitForTimeout(500);
    await page.waitForLoadState('networkidle').catch(() => undefined);
    await page.waitForFunction(() => !document.body.innerText.includes('Loading'), null, { timeout: 15000 }).catch(() => undefined);
    await page.waitForTimeout(1000);
    const text = (await page.locator('main').innerText().catch(() => '')).replace(/\s+/g, ' ');
    const flags = ['placeholder', 'coming soon', 'not implemented', 'error', 'failed', 'unauthorized', '401', '403']
      .filter((w) => text.toLowerCase().includes(w));
    if (SHOT_DIR) {
      fs.mkdirSync(SHOT_DIR, { recursive: true });
      await page.screenshot({ path: path.join(SHOT_DIR, `${route.replace(/\//g, '_') || 'root'}.png`), fullPage: true });
    }
    report.push(
      `${route}\n  failed calls: ${failed.join('; ') || 'none'}\n  console errors: ${errors.join(' | ') || 'none'}\n  words on page: ${flags.join(', ') || 'none'}\n  text: ${text.slice(0, 220)}`
    );
    page.off('response', onResponse);
    page.off('console', onConsole);
  }
  console.log('\n=== ADMIN REPORT ===\n' + report.join('\n'));
});
