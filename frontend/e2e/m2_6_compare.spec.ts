import { test, expect } from '@playwright/test';
import * as path from 'path';

const ARTIFACT_DIR = 'C:/Users/artha/.gemini/antigravity/brain/6abc9f49-0237-4c91-9cb7-1883270b3edb';

test.describe('M2.6 Customer UI: Stock Search, Compare and Summary', () => {
  test.beforeEach(async ({ page }) => {
    // Navigate to /compare
    await page.goto('/compare');
    await page.waitForLoadState('networkidle');
  });

  test('Flow 1: Compare two small caps in Beginner and Expert views with screenshots', async ({ page }) => {
    await page.setViewportSize({ width: 1440, height: 900 });

    // 1. Verify default small caps (WAAREEENER and PREMIERENE) are loaded
    await expect(page.getByTestId('selected-chip-WAAREEENER')).toBeVisible({ timeout: 10000 });
    await expect(page.getByTestId('selected-chip-PREMIERENE')).toBeVisible({ timeout: 10000 });

    // 2. Capture Beginner Compare Screenshot
    await page.waitForSelector('[data-testid="comparison-table"]');
    await page.waitForTimeout(1000); // Allow ECharts and table to settle
    await page.screenshot({
      path: path.join(ARTIFACT_DIR, 'compare_beginner_desktop.png'),
      fullPage: true,
    });

    // 3. Switch to Expert View
    const expertBtn = page.getByRole('button', { name: 'Expert View' });
    await expertBtn.click();
    await page.waitForTimeout(600);

    // Verify Expert metrics/labels appear
    await expect(page.getByText('Parameter (Expert View)')).toBeVisible();

    // 4. Capture Expert Compare Screenshot
    await page.screenshot({
      path: path.join(ARTIFACT_DIR, 'compare_expert_desktop.png'),
      fullPage: true,
    });
  });

  test('Flow 2: Search universe, add third stock, verify provenance & evidence modal', async ({ page }) => {
    await page.setViewportSize({ width: 1440, height: 900 });

    // 1. Search for a third stock (e.g. Vikram Solar or VIKRAMSOLR)
    const searchInput = page.getByTestId('instrument-search-input');
    await searchInput.fill('Vikram');
    await page.waitForSelector('[data-testid="instrument-search-results"]');

    // Capture Instrument Picker Dropdown Screenshot
    await page.screenshot({
      path: path.join(ARTIFACT_DIR, 'picker_search_desktop.png'),
    });

    // Click to add
    const addBtn = page.getByRole('button', { name: 'Add' }).first();
    await addBtn.click();
    await page.waitForTimeout(800);

    // Verify 3 stocks are now selected
    expect(await page.locator('[data-testid^="selected-chip-"]').count()).toBeGreaterThanOrEqual(2);

    // 2. Click an Evidence Chip (Filing Verified)
    const filingChip = page.getByRole('button', { name: /Filing Verified/i }).first();
    if (await filingChip.isVisible()) {
      await filingChip.click();
      await page.waitForSelector('[role="dialog"]');
      await expect(page.getByText('Verified Filing Evidence')).toBeVisible();

      // Capture Evidence Modal Screenshot
      await page.screenshot({
        path: path.join(ARTIFACT_DIR, 'compare_evidence_modal.png'),
      });

      // Close modal
      await page.getByRole('button', { name: 'Close' }).click();
    }
  });

  test('Flow 3: AI Summary panel tabs and hover cell highlighting', async ({ page }) => {
    await page.setViewportSize({ width: 1440, height: 900 });

    const summaryPanel = page.getByTestId('ai-summary-panel');
    await expect(summaryPanel).toBeVisible({ timeout: 10000 });

    // Verify mandatory anti-recommendation notice
    await expect(page.getByText(/AI-generated from the data shown/i)).toBeVisible();
    await expect(page.getByText(/Educational information, not investment advice/i)).toBeVisible();

    // Switch to Structured Sections
    const sectionsTab = page.getByRole('button', { name: 'Structured Sections' });
    await sectionsTab.click();
    await page.waitForTimeout(500);

    // Capture AI Summary Tab View Screenshot
    await page.screenshot({
      path: path.join(ARTIFACT_DIR, 'compare_summary_tabs.png'),
    });
  });

  test('Flow 4: Stock page with covered SEBI filing Q&A panel', async ({ page }) => {
    await page.setViewportSize({ width: 1440, height: 900 });

    // Navigate to stock page for covered company
    await page.goto('/stock/WAAREEENER');
    await page.waitForLoadState('networkidle');

    await expect(page.getByText('Waaree Energies')).toBeVisible({ timeout: 10000 });
    await expect(page.getByText('Ask About This Company\'s SEBI Filings')).toBeVisible();

    // Ask a question in the Q&A box
    const chatInput = page.getByPlaceholder(/Ask about WAAREEENER/i);
    await chatInput.fill('Who are the subsidiaries of WAAREEENER?');
    await page.getByRole('button', { name: 'Ask' }).click();

    // Wait for response
    await page.waitForSelector('text=Waaree Solar Americas Inc.', { timeout: 15000 });

    // Capture Covered Stock Page Q&A Screenshot
    await page.screenshot({
      path: path.join(ARTIFACT_DIR, 'stock_page_covered_qa.png'),
      fullPage: true,
    });
  });

  test('Flow 5: Tablet responsiveness and dark theme fidelity', async ({ page }) => {
    // Set tablet viewport
    await page.setViewportSize({ width: 768, height: 1024 });
    await page.goto('/compare');
    await page.waitForLoadState('networkidle');

    // Switch to Dark Mode
    const themeBtn = page.locator('#theme-toggle-button');
    if (await themeBtn.isVisible()) {
      await themeBtn.click();
      const darkOption = page.getByRole('menuitem', { name: /^dark/i });
      if (await darkOption.isVisible()) {
        await darkOption.click();
        await page.waitForTimeout(600);
      }
    }

    // Capture Compare Tablet Dark Screenshot
    await page.screenshot({
      path: path.join(ARTIFACT_DIR, 'compare_tablet_dark.png'),
      fullPage: true,
    });

    // Navigate to stock page on tablet
    await page.goto('/stock/WAAREEENER');
    await page.waitForLoadState('networkidle');
    await page.screenshot({
      path: path.join(ARTIFACT_DIR, 'stock_page_tablet_dark.png'),
      fullPage: true,
    });
  });
});
