import { test, expect, Page } from '@playwright/test';
import * as path from 'path';

/**
 * M2.6 Customer UI: Compare, its summary panel and the Stock page filing Q&A, on the
 * 33-company set. Comparison data, prices and evidence come from the local API.
 * The two endpoints that can call an LLM (compare summary, filing Q&A) are stubbed with
 * recorded shapes, so these tests never make a live LLM call.
 */

const ARTIFACT_DIR = 'test_output';
const AS_OF = '2026-11-26T00:00:00Z';

const envelope = (data: unknown) =>
  JSON.stringify({ schema_version: '1.0', status: 'ok', data, warnings: [], evidence_ids: [] });

const SUMMARY = {
  summary: {
    sections: [
      {
        key: 'headline',
        title: 'Headline',
        bullets: [{ text: 'Both are large IT services companies of different sizes.', value_ids: [], instrument_ids: [] }],
      },
    ],
    beginner_summary: [],
    expert_summary: [],
    data_gaps: [],
    lead_sentence: 'Both are large IT services companies of different sizes.',
    simple_takeaways: [{ text: 'TCS has the larger market size.', value_ids: [], metric_id: 'market_cap' }],
    suggested_questions: [],
  },
  fact_pack_hash: 'e2e',
  generated_by: 'deterministic_template',
  source_path: 'template',
  model_id: 'template',
  prompt_version: 'v2',
  cached: false,
  as_of: AS_OF,
  disclaimer: 'Educational information, not investment advice. Not a SEBI-registered adviser or research analyst.',
  ai_notice: 'Generated from the data in the table.',
  data_origin: 'REAL',
  check_results: null,
  value_refs: {},
};

async function stubLlmEndpoints(page: Page) {
  await page.route('**/v1/compare/summary', (r) =>
    r.fulfill({ status: 200, contentType: 'application/json', body: envelope(SUMMARY) }),
  );
  await page.route('**/v1/chat/query', (r) =>
    r.fulfill({
      status: 200,
      contentType: 'application/json',
      body: envelope({
        route: 'GRAPH',
        answer: 'Waaree Energies lists Waaree Solar Americas Inc. among its subsidiaries.',
        citations: [],
        suggested_followups: [],
        warnings: [],
        trace: null,
        related_entities: [],
      }),
    }),
  );
}


/** Beginner view folds the full scorecard behind "See every number". */
async function showScorecard(page: Page) {
  const table = page.getByTestId('comparison-table');
  if (!(await table.isVisible())) {
    await page.getByRole('button', { name: /Show full scorecard/ }).click();
  }
  await expect(table).toBeVisible({ timeout: 20000 });
}

test.describe('M2.6 Customer UI: Stock Search, Compare and Summary', () => {
  test.beforeEach(async ({ page }) => {
    await stubLlmEndpoints(page);
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto('/compare?ids=TCS,INFY');
    await expect(page.getByTestId('selected-chip-TCS')).toBeVisible({ timeout: 20000 });
  });

  test('Flow 1: Compare two stocks in Beginner and Expert views with screenshots', async ({ page }) => {
    await expect(page.getByTestId('selected-chip-INFY')).toBeVisible();
    await expect(page.getByTestId('at-a-glance-section')).toBeVisible({ timeout: 20000 });
    await showScorecard(page);
    await expect(page.getByText('Parameter (Beginner View)')).toBeVisible();
    await page.screenshot({ path: path.join(ARTIFACT_DIR, 'compare_beginner_desktop.png'), fullPage: true });

    await page.getByRole('button', { name: 'Expert View' }).click();
    await expect(page.getByText('Parameter (Expert View)')).toBeVisible();
    await page.screenshot({ path: path.join(ARTIFACT_DIR, 'compare_expert_desktop.png'), fullPage: true });
  });

  test('Flow 2: Search the 33 companies, add a third stock, open filing evidence', async ({ page }) => {
    await page.getByTestId('instrument-search-input').fill('HDFC');
    await expect(page.getByTestId('instrument-search-results')).toBeVisible({ timeout: 10000 });
    await page.screenshot({ path: path.join(ARTIFACT_DIR, 'picker_search_desktop.png') });

    await page.getByTestId('instrument-search-results').getByRole('button', { name: 'Add' }).first().click();
    await expect(page.locator('[data-testid^="selected-chip-"]')).toHaveCount(3);

    // A value verified from a filing opens the in-app evidence viewer
    await showScorecard(page);
    const verified = page.getByTestId('provenance-badge').filter({ hasText: 'Verified from filing' }).first();
    if (await verified.isVisible()) {
      await verified.click();
      const dialog = page.getByRole('dialog', { name: /Verified Filing Evidence/ });
      await expect(dialog).toBeVisible();
      await page.screenshot({ path: path.join(ARTIFACT_DIR, 'compare_evidence_modal.png') });
      await page.getByRole('button', { name: 'Close evidence modal' }).click();
      await expect(dialog).toBeHidden();
    }
  });

  test('Flow 3: Summary panel shows the notice and switches between Simple and Detailed', async ({ page }) => {
    const panel = page.getByTestId('ai-summary-panel');
    await expect(panel).toBeVisible({ timeout: 20000 });
    await expect(panel.getByText(/not investment advice/i)).toBeVisible();
    await expect(panel.getByText('Both are large IT services companies of different sizes.').first()).toBeVisible();

    await panel.getByRole('button', { name: 'Detailed', exact: true }).click();
    await expect(panel.getByText('Detailed Analytical View')).toBeVisible();
    await page.screenshot({ path: path.join(ARTIFACT_DIR, 'compare_summary_tabs.png') });
  });

  test('Flow 4: Stock page with covered SEBI filing Q&A panel', async ({ page }) => {
    await page.goto('/stock/WAAREEENER');
    await expect(page.getByText('Waaree Energies').first()).toBeVisible({ timeout: 20000 });
    await expect(page.getByText("Ask About This Company's SEBI Filings", { exact: false })).toBeVisible();

    await page.getByPlaceholder(/Ask about WAAREEENER/i).fill('Who are the subsidiaries of WAAREEENER?');
    await page.getByRole('button', { name: 'Ask', exact: true }).click();
    await expect(page.getByText(/Waaree Solar Americas Inc\./)).toBeVisible({ timeout: 15000 });
    await page.screenshot({ path: path.join(ARTIFACT_DIR, 'stock_page_covered_qa.png'), fullPage: true });
  });

  test('Flow 5: Tablet layout in the dark theme', async ({ page }) => {
    await page.addInitScript(() => localStorage.setItem('regintel_theme', 'dark'));
    await page.setViewportSize({ width: 768, height: 1024 });
    await page.goto('/compare?ids=TCS,INFY');
    await expect(page.getByTestId('selected-chip-TCS')).toBeVisible({ timeout: 20000 });
    await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
    expect(await page.evaluate(() => document.scrollingElement!.scrollWidth <= window.innerWidth)).toBe(true);
    await page.screenshot({ path: path.join(ARTIFACT_DIR, 'compare_tablet_dark.png'), fullPage: true });

    await page.goto('/stock/WAAREEENER');
    await expect(page.getByText('Waaree Energies').first()).toBeVisible({ timeout: 20000 });
    await page.screenshot({ path: path.join(ARTIFACT_DIR, 'stock_page_tablet_dark.png'), fullPage: true });
  });
});
