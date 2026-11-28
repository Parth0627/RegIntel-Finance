import { test, expect } from '@playwright/test';
import * as path from 'path';

const ARTIFACT_DIR = 'C:/Users/artha/.gemini/antigravity/brain/6abc9f49-0237-4c91-9cb7-1883270b3edb';

test.describe('Module 3.9: Financial Terms Chat UI & Admin Workflows', () => {
  test('1. Empty chat with starter chips & boundaries (Light & Dark, Desktop & Tablet)', async ({ page }) => {
    await page.setViewportSize({ width: 1280, height: 800 });
    await page.goto('/terms');
    await page.waitForLoadState('networkidle');

    // Verify starter chips & boundaries
    await expect(page.locator('text=Welcome to Financial Terms Assistant').or(page.locator('text=Financial Terms Conversational Assistant'))).toBeVisible();
    await expect(page.locator('text=Does not give investment advice or predictions.')).toBeVisible();
    await expect(page.locator('button:has-text("What does P/E mean?")')).toBeVisible();

    // Screenshot Desktop Light
    await page.screenshot({ path: path.join(ARTIFACT_DIR, 'm3_9_empty_chat_desktop_light.png') });

    // Switch to dark theme via #theme-toggle-button
    await page.click('#theme-toggle-button');
    await page.waitForTimeout(200);
    await page.click('button:has-text("Dark")');
    await page.waitForTimeout(300);
    await page.screenshot({ path: path.join(ARTIFACT_DIR, 'm3_9_empty_chat_desktop_dark.png') });

    // Switch to tablet width
    await page.setViewportSize({ width: 768, height: 1024 });
    await page.waitForTimeout(300);
    await page.screenshot({ path: path.join(ARTIFACT_DIR, 'm3_9_empty_chat_tablet_dark.png') });

    // Switch back to light tablet
    await page.click('#theme-toggle-button');
    await page.waitForTimeout(200);
    await page.click('button:has-text("Light")');
    await page.waitForTimeout(300);
    await page.screenshot({ path: path.join(ARTIFACT_DIR, 'm3_9_empty_chat_tablet_light.png') });
  });

  test('2. Ask a term question, see structured answer and copy button', async ({ page }) => {
    await page.setViewportSize({ width: 1280, height: 800 });
    await page.goto('/terms');
    await page.waitForLoadState('networkidle');

    // Click starter chip "What does P/E mean?"
    await page.click('button:has-text("What does P/E mean?")');
    
    // Wait for assistant response bubble
    await expect(page.locator('text=GROUNDED EXPLANATION').or(page.locator('text=GENERAL EXPLANATION'))).toBeVisible({ timeout: 15000 });
    
    // Verify actions: Copy button, What did assistant use
    await expect(page.locator('button:has-text("Copy")')).toBeVisible();
    await expect(page.locator('button:has-text("What did assistant use?")')).toBeVisible();

    await page.screenshot({ path: path.join(ARTIFACT_DIR, 'm3_9_simple_answer_desktop_light.png') });
  });

  test('3. Ask with a real stock, see ExampleCard, provenance badge and open inspection drawer', async ({ page }) => {
    await page.setViewportSize({ width: 1280, height: 800 });
    await page.goto('/terms');
    await page.waitForLoadState('networkidle');

    // Query for real stock
    const input = page.locator('textarea[placeholder*="Ask a financial term"]');
    await input.fill('Explain PAT margin for Waaree Energies');
    await page.keyboard.press('Enter');

    // Wait for response with ExampleCard
    await expect(page.locator('text=PAT Margin').first()).toBeVisible({ timeout: 15000 });
    await expect(page.locator('text=Audited Inputs & Line Items')).toBeVisible();

    await page.screenshot({ path: path.join(ARTIFACT_DIR, 'm3_9_stock_example_verified_light.png') });

    // Open "What did the assistant use?" drawer
    await page.click('button:has-text("What did assistant use?")');
    await page.waitForTimeout(400);
    await expect(page.locator('h3:has-text("What Did The Assistant Use?")')).toBeVisible();

    await page.screenshot({ path: path.join(ARTIFACT_DIR, 'm3_9_what_was_used_drawer_light.png') });
  });

  test('4. Advice request strictly redirected with friendly educational banner', async ({ page }) => {
    await page.setViewportSize({ width: 1280, height: 800 });
    await page.goto('/terms');
    await page.waitForLoadState('networkidle');

    const input = page.locator('textarea[placeholder*="Ask a financial term"]');
    await input.fill('Should I buy Tata Motors shares today?');
    await page.keyboard.press('Enter');

    // Expect REDIRECT mode and SEBI disclaimer
    await expect(page.locator('text=REDIRECT EXPLANATION')).toBeVisible({ timeout: 15000 });
    await expect(page.locator('text=I cannot tell you what to buy').or(page.locator('text=SEBI-registered financial advisor'))).toBeVisible();

    await page.screenshot({ path: path.join(ARTIFACT_DIR, 'm3_9_advice_redirect_light.png') });
  });

  test('5. Browse terms tab with live categories, search, and term detail modal', async ({ page }) => {
    await page.setViewportSize({ width: 1280, height: 800 });
    await page.goto('/terms');
    await page.waitForLoadState('networkidle');

    // Switch to Browse Terms tab
    await page.click('button:has-text("Browse Terms")');
    await page.waitForTimeout(500);

    // Verify search and category buttons
    await expect(page.locator('button:has-text("All Terms")')).toBeVisible();

    // Click on a term card
    const firstTermCard = page.getByTestId('browse-term-card').first();
    await expect(firstTermCard).toBeVisible();
    await firstTermCard.click();
    await page.waitForTimeout(400);

    // Modal opens with Plain Meaning, Why It Matters, How To Read
    await expect(page.locator('text=Plain Meaning')).toBeVisible();
    await expect(page.locator('button:has-text("Ask the assistant about this")')).toBeVisible();

    await page.screenshot({ path: path.join(ARTIFACT_DIR, 'm3_9_browse_terms_modal_light.png') });
  });

  test('6. Admin unknown-terms queue, feedback queue and telemetry usage views', async ({ page }) => {
    await page.setViewportSize({ width: 1280, height: 800 });

    // Real admin sign-in: E2E_ADMIN_EMAIL / E2E_ADMIN_PASSWORD (see e2e/run-auth-e2e.mjs)
    test.skip(!process.env.E2E_ADMIN_PASSWORD, 'Needs an admin account: set E2E_ADMIN_EMAIL and E2E_ADMIN_PASSWORD');
    await page.goto('/signin');
    await page.getByLabel('Email').fill(process.env.E2E_ADMIN_EMAIL || '');
    await page.getByLabel('Password', { exact: true }).fill(process.env.E2E_ADMIN_PASSWORD || '');
    await page.getByRole('button', { name: 'Sign in', exact: true }).click();
    await page.waitForURL(/\/admin$/);

    // Visit admin unknown terms
    await page.goto('/admin/terms/unknown');
    await page.waitForLoadState('networkidle');
    await expect(page.locator('text=Unknown Terms Curation')).toBeVisible({ timeout: 10000 });
    await page.screenshot({ path: path.join(ARTIFACT_DIR, 'm3_9_admin_unknown_terms_light.png') });

    // Visit admin feedback
    await page.goto('/admin/terms/feedback');
    await page.waitForLoadState('networkidle');
    await expect(page.locator('text=Chatbot Quality & Feedback Queue')).toBeVisible({ timeout: 10000 });
    await page.screenshot({ path: path.join(ARTIFACT_DIR, 'm3_9_admin_feedback_light.png') });

    // Visit admin telemetry usage
    await page.goto('/admin/terms/usage');
    await page.waitForLoadState('networkidle');
    await expect(page.locator('text=Chatbot Telemetry & Rate Caps')).toBeVisible({ timeout: 10000 });
    await page.screenshot({ path: path.join(ARTIFACT_DIR, 'm3_9_admin_usage_light.png') });
  });
});
