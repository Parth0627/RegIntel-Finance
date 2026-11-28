/**
 * Unknown term -> draft -> approval refused while placeholders remain -> edit -> approve.
 * Runs on the isolated test API (`node e2e/run-auth-e2e.mjs glossary-editing`), whose database copy
 * holds the learner query "explain cup and handle chart pattern.".
 */
import { test, expect, Page } from '@playwright/test';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ADMIN_EMAIL = process.env.E2E_ADMIN_EMAIL || '';
const ADMIN_PASSWORD = process.env.E2E_ADMIN_PASSWORD || '';
const SHOTS = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..', 'docs', 'screenshots', 'glossary-editing');
const QUERY = 'explain cup and handle chart pattern.';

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

const go = (page: Page, route: string) =>
  page.evaluate((r) => {
    window.history.pushState({}, '', r);
    window.dispatchEvent(new PopStateEvent('popstate'));
  }, route);

test('draft a learner query, fix it in the editor, then approve', async ({ page }) => {
  test.setTimeout(120000);
  await page.goto('/signin');
  await page.getByLabel('Email').fill(ADMIN_EMAIL);
  await page.getByLabel('Password', { exact: true }).fill(ADMIN_PASSWORD);
  await page.getByRole('button', { name: 'Sign in', exact: true }).click();
  await expect(page).toHaveURL(/\/admin$/);

  await go(page, '/admin/terms/unknown');
  const row = page.locator('tr', { hasText: QUERY });
  await expect(row).toBeVisible();
  await row.getByRole('button', { name: /Draft into Glossary/ }).click();
  await expect(page.getByTestId('draft-name-preview')).toHaveText('Cup and handle chart pattern');
  await page.locator('textarea').fill('Learners ask about this chart pattern often (17 times).');
  await shot(page, '01-draft-dialog');
  await page.getByRole('button', { name: 'Confirm Draft' }).click();
  await expect(page.getByText(/Successfully drafted/)).toBeVisible();

  await go(page, '/admin/glossary');
  await page.getByRole('button', { name: /Needs Review/ }).click();
  await page.getByText('Cup and handle chart pattern', { exact: true }).first().click();
  await page.getByRole('button', { name: 'Approve Term' }).click();
  await expect(page.getByText(/Not approved: Finish these fields before approving/)).toBeVisible();
  await shot(page, '02-approval-refused');

  await page.getByTestId('glossary-edit').click();
  await page.getByTestId('edit-name').fill('Cup and Handle Pattern');
  await page.getByTestId('edit-category').selectOption('technical');
  await page.getByTestId('edit-definition').fill(
    'A price-chart shape where the price falls and recovers in a rounded "U" (the cup), then drifts slightly lower or sideways for a short time (the handle), near the level where the cup started.'
  );
  await page.getByTestId('edit-plain').fill(
    'Picture a tea cup seen from the side. The price dips, climbs back up slowly, pauses with a small dip, and ends up near its earlier high.'
  );
  await page.getByTestId('edit-why').fill(
    "Chart readers use it to describe how a stock's price moved over weeks or months, and it often comes up in market commentary."
  );
  await page.getByTestId('edit-how').fill(
    'Look for a smooth, rounded bottom rather than a sharp "V", and a handle that is smaller and shorter than the cup. Volume is often lower during the handle.'
  );
  await page.getByTestId('edit-limits').fill(
    "It describes past prices, not a forecast. People draw it differently, and it says nothing about the company's business or finances."
  );
  await page.getByTestId('edit-aliases').fill('cup-and-handle\ncup with handle');
  await shot(page, '03-editor');
  await page.getByTestId('edit-save').click();
  await expect(page.getByText('Saved changes to "Cup and Handle Pattern".')).toBeVisible();

  await page.getByRole('button', { name: 'Approve Term' }).click();
  await expect(page.getByText('"Cup and Handle Pattern" approved. Learners can see it now.')).toBeVisible();
  await shot(page, '04-approved');
});
