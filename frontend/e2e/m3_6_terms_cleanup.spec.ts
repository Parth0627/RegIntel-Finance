import { test, expect } from '@playwright/test';
import * as path from 'path';

const ARTIFACT_DIR = 'C:/Users/artha/.gemini/antigravity/brain/6abc9f49-0237-4c91-9cb7-1883270b3edb';

test.describe('Module 3.6: Terms Chatbot Cleanup & Defect Verification', () => {
  test('Page header, customer navigation hygiene, category counts, and absence of quizzes (Desktop Light)', async ({ page }, testInfo) => {
    test.skip(testInfo.project.name !== 'desktop', 'Desktop-only test');

    // 1. Visit /terms as customer
    await page.goto('/terms');
    await page.waitForLoadState('networkidle');

    // Verify Title: "Financial terms" (No "MODULE 3" wording)
    const headerTitle = page.locator('h1:has-text("Financial terms")');
    await expect(headerTitle).toBeVisible();
    await expect(page.locator('text=Module 3')).toHaveCount(0);
    await expect(page.locator('text=Interactive Guide')).toHaveCount(0);
    await expect(page.locator('text=Flashcards Mode')).toHaveCount(0);

    // Verify Customer Navigation has NO "Design System" link
    const nav = page.locator('nav');
    await expect(nav.locator('text=Design System')).toHaveCount(0);

    // Verify Category Filters have live counts and Regulatory (empty) is hidden
    await expect(page.locator('button:has-text("All Categories (40)")')).toBeVisible({ timeout: 10000 });
    await expect(page.locator('button:has-text("Ownership (7)")')).toBeVisible();
    await expect(page.locator('button:has-text("Profitability (10)")')).toBeVisible();
    await expect(page.locator('button:has-text("Regulatory")')).toHaveCount(0);

    // Click "Ownership (7)" and ensure 7 terms are listed (no "No terms found")
    await page.click('button:has-text("Ownership (7)")');
    await page.waitForTimeout(300);
    await expect(page.locator('text=No terms found')).toHaveCount(0);
    await expect(page.locator('button:has-text("Promoter")').first()).toBeVisible();

    // Reset to "All Categories" and click PAT Margin
    await page.click('button:has-text("All Categories (40)")');
    await page.waitForTimeout(300);
    await page.locator('button:has-text("Profit After Tax Margin")').first().click();
    await page.waitForTimeout(500);

    // Verify Provenance Badge: "Synthetic Example (Not Company Data)"
    const badge = page.locator('text=Synthetic Example (Not Company Data)');
    await expect(badge).toBeVisible();

    // Verify absence of misleading claims: No "ground truth", No "Verified against filing"
    await expect(page.locator('text=Grounded in evidence IDs: []')).toHaveCount(0);
    await expect(page.locator('text=Verified against filing ground truth')).toHaveCount(0);

    // Verify readable statutory citations exist and do not contain raw dict syntax
    const citations = page.locator('text=Authoritative Source Authorities:');
    await expect(citations).toBeVisible();
    const bodyText = await page.innerText('body');
    expect(bodyText).not.toContain("{'source_type'");
    expect(bodyText).not.toContain('template_fallback');
    expect(bodyText).not.toContain('Deterministic Ground Truth');

    // Verify NO quiz components exist anywhere
    await expect(page.locator('text=Comprehension Tasks & 2-Question Quiz')).toHaveCount(0);
    await expect(page.locator('text=Task 1:')).toHaveCount(0);
    await expect(page.locator('button:has-text("Submit Answer")')).toHaveCount(0);

    // Take Desktop Light Screenshot
    await page.screenshot({
      path: path.join(ARTIFACT_DIR, 'terms_clean_desktop_light.png'),
      fullPage: true,
    });
  });

  test('Desktop Dark Theme Verification', async ({ page }, testInfo) => {
    test.skip(testInfo.project.name !== 'desktop', 'Desktop-only test');

    await page.goto('/terms');
    await page.waitForLoadState('networkidle');

    // Switch to Dark Theme
    const themeToggle = page.locator('button[aria-label="Toggle Theme"], button:has-text("Dark"), button:has-text("Theme")').first();
    if (await themeToggle.isVisible()) {
      await themeToggle.click();
      await page.waitForTimeout(300);
    } else {
      await page.evaluate(() => document.documentElement.setAttribute('data-theme', 'dark'));
    }

    await page.waitForTimeout(400);
    await page.screenshot({
      path: path.join(ARTIFACT_DIR, 'terms_clean_desktop_dark.png'),
      fullPage: true,
    });
  });

  test('Tablet Light and Dark Theme Verification', async ({ page }, testInfo) => {
    test.skip(testInfo.project.name !== 'tablet', 'Tablet-only test');

    // Tablet Light
    await page.goto('/terms');
    await page.waitForLoadState('networkidle');
    await page.evaluate(() => document.documentElement.setAttribute('data-theme', 'light'));
    await page.waitForTimeout(400);

    await page.screenshot({
      path: path.join(ARTIFACT_DIR, 'terms_clean_tablet_light.png'),
      fullPage: true,
    });

    // Tablet Dark
    await page.evaluate(() => document.documentElement.setAttribute('data-theme', 'dark'));
    await page.waitForTimeout(400);

    await page.screenshot({
      path: path.join(ARTIFACT_DIR, 'terms_clean_tablet_dark.png'),
      fullPage: true,
    });
  });
});
