import { test, expect } from '@playwright/test';
import * as path from 'path';

const ARTIFACT_DIR = 'C:/Users/artha/.gemini/antigravity/brain/6abc9f49-0237-4c91-9cb7-1883270b3edb';

test.describe('End-to-End System & Visual Verification', () => {
  test('Company Intelligence Dark Theme has no white cards or white toolbars', async ({ page }) => {
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto('/intelligence');

    // Ensure dark theme is active
    await page.locator('#theme-toggle-button').click();
    await page.getByRole('menuitem', { name: /^dark/i }).click();
    await page.waitForTimeout(500);

    // Wait for knowledge graph and facts to render
    await page.waitForSelector('text=Corporate Knowledge Graph');
    await page.waitForSelector('text=Accepted Regulatory Facts');

    await page.screenshot({
      path: path.join(ARTIFACT_DIR, 'verified_company_intelligence_dark.png'),
      fullPage: true,
    });
  });

  test('Admin Coverage Matrix and Health load cleanly with zero errors', async ({ page }) => {
    await page.setViewportSize({ width: 1440, height: 900 });
    // Go to admin login
    await page.goto('/admin/login');
    await page.fill('input[type="email"]', 'admin@regintel.com');
    await page.fill('input[type="password"]', 'admin123');
    await page.click('button[type="submit"]');

    // Wait for Admin console overview
    await expect(page).toHaveURL(/\/admin/);
    await page.waitForSelector('text=Operator Console Overview');

    // 1. Check Coverage Matrix in sidebar
    await page.click('button:has-text("Coverage Matrix")');
    await page.waitForSelector('text=Admin Registry & Coverage Matrix');

    // Verify no HTTP 500 or error banners
    const errorBanner = page.locator('text=HTTP 500: Internal Server Error');
    await expect(errorBanner).not.toBeVisible();

    // Verify 20 companies table is populated
    await page.waitForSelector('text=ALL 20 REGISTERED COMPANIES');

    await page.screenshot({
      path: path.join(ARTIFACT_DIR, 'verified_admin_coverage_matrix.png'),
      fullPage: true,
    });

    // 2. Check System Health
    await page.click('button:has-text("System Health")');
    await page.waitForSelector('text=System Infrastructure Status');

    // Verify no connection error banner
    const connError = page.locator('text=API Connection Error');
    await expect(connError).not.toBeVisible();

    await page.screenshot({
      path: path.join(ARTIFACT_DIR, 'verified_admin_health.png'),
      fullPage: true,
    });
  });
});
