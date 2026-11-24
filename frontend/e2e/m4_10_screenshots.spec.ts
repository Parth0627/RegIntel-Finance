import { test, expect } from '@playwright/test';
import * as path from 'path';

const ARTIFACT_DIR = 'C:/Users/artha/.gemini/antigravity/brain/6abc9f49-0237-4c91-9cb7-1883270b3edb';

test('Capture M4.10 Practice Goals and Hindsight Stress screenshots', async ({ page }) => {
  test.setTimeout(60000);

  // 1. Desktop Light View
  await page.setViewportSize({ width: 1280, height: 850 });
  await page.goto('/portfolio');
  await page.evaluate(() => document.documentElement.setAttribute('data-theme', 'light'));
  await page.waitForTimeout(1000);

  // Click on "Goals & Stress Review" tab
  const extrasTab = page.locator('button:has-text("Goals & Stress Review")');
  await extrasTab.click();
  await page.waitForTimeout(1500);

  // Screenshot 1: Desktop Light
  await page.screenshot({
    path: path.join(ARTIFACT_DIR, 'm4_10_goals_stress_desktop_light.png'),
    fullPage: false,
  });

  // 2. Desktop Dark View
  await page.evaluate(() => document.documentElement.setAttribute('data-theme', 'dark'));
  await page.waitForTimeout(600);
  await page.screenshot({
    path: path.join(ARTIFACT_DIR, 'm4_10_goals_stress_desktop_dark.png'),
    fullPage: false,
  });

  // 3. Tablet Light View
  await page.setViewportSize({ width: 768, height: 1024 });
  await page.evaluate(() => document.documentElement.setAttribute('data-theme', 'light'));
  await page.waitForTimeout(600);
  await page.screenshot({
    path: path.join(ARTIFACT_DIR, 'm4_10_goals_stress_tablet_light.png'),
    fullPage: false,
  });

  // 4. Tablet Dark View
  await page.evaluate(() => document.documentElement.setAttribute('data-theme', 'dark'));
  await page.waitForTimeout(600);
  await page.screenshot({
    path: path.join(ARTIFACT_DIR, 'm4_10_goals_stress_tablet_dark.png'),
    fullPage: false,
  });
});
