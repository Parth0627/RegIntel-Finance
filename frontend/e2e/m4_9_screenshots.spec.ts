import { test, expect } from '@playwright/test';
import * as path from 'path';

const ARTIFACT_DIR = 'C:/Users/artha/.gemini/antigravity/brain/6abc9f49-0237-4c91-9cb7-1883270b3edb';

test('Capture M4.9 Decisions and Debrief v2 screenshots', async ({ page }) => {
  test.setTimeout(60000);

  // Desktop Light
  await page.setViewportSize({ width: 1280, height: 800 });
  await page.goto('/portfolio');
  await page.evaluate(() => document.documentElement.setAttribute('data-theme', 'light'));
  await page.waitForTimeout(1000);

  // Open Trade Modal
  const tradeBtn = page.locator('button:has-text("Trade")').first();
  if (await tradeBtn.isVisible()) {
    await tradeBtn.click();
    await page.waitForTimeout(500);

    const modal = page.locator('div[role="dialog"]');
    const symbolInput = modal.locator('#symbol-search-input');
    if (await symbolInput.isVisible()) {
      await symbolInput.fill('RELIANCE');
      await page.waitForTimeout(600);
      const dropdownOption = modal.locator('button').filter({ hasText: 'RELIANCE' }).first();
      if (await dropdownOption.isVisible()) {
        await dropdownOption.click();
        await page.waitForTimeout(500);
      }
    }

    // Toggle reasons
    const reasonChip = modal.locator('button:has-text("I understand the business")');
    if (await reasonChip.isVisible()) {
      await reasonChip.click();
    }
    const profitChip = modal.locator('button:has-text("Price relative to profit looks low")');
    if (await profitChip.isVisible()) {
      await profitChip.click();
    }

    // Select horizon
    const horizonBtn = modal.locator('button:has-text("Months")');
    if (await horizonBtn.isVisible()) {
      await horizonBtn.click();
    }

    // Enter note
    const noteArea = modal.locator('textarea');
    if (await noteArea.isVisible()) {
      await noteArea.fill('Disciplined accumulation thesis with multi-quarter horizon.');
    }

    // Submit order
    const submitBtn = modal.locator('button[type="submit"]');
    if (await submitBtn.isEnabled()) {
      await submitBtn.click();
      await page.waitForTimeout(2000);
    } else {
      const closeBtn = modal.locator('button[aria-label="Close order ticket"]');
      if (await closeBtn.isVisible()) await closeBtn.click();
    }
  }

  // Go to Decisions Journal tab
  const decisionsTab = page.locator('button:has-text("Decisions Journal")');
  await decisionsTab.click();
  await page.waitForTimeout(1000);

  // Screenshot 1: Desktop Light
  await page.screenshot({
    path: path.join(ARTIFACT_DIR, 'm4_9_decisions_desktop_light.png'),
    fullPage: false,
  });

  // Screenshot 2: Desktop Dark
  await page.evaluate(() => document.documentElement.setAttribute('data-theme', 'dark'));
  await page.waitForTimeout(600);
  await page.screenshot({
    path: path.join(ARTIFACT_DIR, 'm4_9_decisions_desktop_dark.png'),
    fullPage: false,
  });

  // Switch to Debrief tab for Debrief v2
  const debriefTab = page.locator('button:has-text("AI Session Debrief")');
  await debriefTab.click();
  await page.waitForTimeout(600);

  // Check the "Include my notes in debrief" checkbox
  const notesCheckbox = page.locator('input[type="checkbox"]');
  if (await notesCheckbox.isVisible()) {
    await notesCheckbox.check();
  }

  // Switch to Detailed View
  const detailedBtn = page.locator('button:has-text("Detailed (7 Sections)")');
  if (await detailedBtn.isVisible()) {
    await detailedBtn.click();
    await page.waitForTimeout(400);
  }

  // Generate Debrief
  const genBtn = page.locator('button:has-text("Generate Session Debrief"), button:has-text("Regenerate Debrief")').first();
  if (await genBtn.isVisible()) {
    await genBtn.click();
    await page.waitForTimeout(3500);
  }

  // Tablet Viewport 768x1024
  await page.setViewportSize({ width: 768, height: 1024 });

  // Screenshot 3: Tablet Dark
  await page.evaluate(() => document.documentElement.setAttribute('data-theme', 'dark'));
  await page.waitForTimeout(600);
  await page.screenshot({
    path: path.join(ARTIFACT_DIR, 'm4_9_debrief_v2_tablet_dark.png'),
    fullPage: false,
  });

  // Screenshot 4: Tablet Light
  await page.evaluate(() => document.documentElement.setAttribute('data-theme', 'light'));
  await page.waitForTimeout(600);
  await page.screenshot({
    path: path.join(ARTIFACT_DIR, 'm4_9_debrief_v2_tablet_light.png'),
    fullPage: false,
  });
});
