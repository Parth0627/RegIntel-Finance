import { test, expect } from '@playwright/test';
import * as path from 'path';

const ARTIFACT_DIR = 'C:/Users/artha/.gemini/antigravity/brain/6abc9f49-0237-4c91-9cb7-1883270b3edb';

test.describe('M1.14 Theme Switching & Visual Fidelity', () => {
  test('a first visit with no saved choice opens in light', async ({ page }) => {
    await page.goto('/');
    await page.evaluate(() => localStorage.removeItem('regintel_theme'));
    await page.reload();
    await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');
  });

  test('Toggle switches html[data-theme] and persists across reloads', async ({ page }) => {
    await page.goto('/');

    // Check initial state
    const html = page.locator('html');
    const initialTheme = await html.getAttribute('data-theme');
    expect(['light', 'dark']).toContain(initialTheme);

    // Open ThemeToggle dropdown menu
    const themeBtn = page.locator('#theme-toggle-button');
    await themeBtn.click();

    // Select Dark
    const darkOption = page.getByRole('menuitem', { name: /^dark/i });
    await darkOption.click();

    await expect(html).toHaveAttribute('data-theme', 'dark');

    // Reload and check persistence
    await page.reload();
    await expect(html).toHaveAttribute('data-theme', 'dark');

    // Select Light
    await page.locator('#theme-toggle-button').click();
    await page.getByRole('menuitem', { name: /^light/i }).click();
    await expect(html).toHaveAttribute('data-theme', 'light');

    // Reload and check persistence
    await page.reload();
    await expect(html).toHaveAttribute('data-theme', 'light');
  });

  test('Captures theme screenshots at 1440px (Desktop) and 1024px (Tablet)', async ({ page }) => {
    // 1. Desktop Dark
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto('/');
    
    // Switch to dark mode
    await page.locator('#theme-toggle-button').click();
    await page.getByRole('menuitem', { name: /^dark/i }).click();
    await page.waitForTimeout(600);

    // Wait for company page content
    await page.waitForSelector('text=Corporate Knowledge Graph');
    await page.screenshot({
      path: path.join(ARTIFACT_DIR, 'company_intelligence_dark_desktop.png'),
      fullPage: true,
    });

    // 2. Desktop Light
    await page.locator('#theme-toggle-button').click();
    await page.getByRole('menuitem', { name: /^light/i }).click();
    await page.waitForTimeout(600);

    await page.screenshot({
      path: path.join(ARTIFACT_DIR, 'company_intelligence_light_desktop.png'),
      fullPage: true,
    });

    // 3. Tablet Dark
    await page.setViewportSize({ width: 1024, height: 768 });
    await page.locator('#theme-toggle-button').click();
    await page.getByRole('menuitem', { name: /^dark/i }).click();
    await page.waitForTimeout(600);

    await page.screenshot({
      path: path.join(ARTIFACT_DIR, 'company_intelligence_dark_tablet.png'),
      fullPage: true,
    });

    // 4. Tablet Light
    await page.locator('#theme-toggle-button').click();
    await page.getByRole('menuitem', { name: /^light/i }).click();
    await page.waitForTimeout(600);

    await page.screenshot({
      path: path.join(ARTIFACT_DIR, 'company_intelligence_light_tablet.png'),
      fullPage: true,
    });

    // 5. Design System Dark & Light
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.getByRole('button', { name: /design system/i }).click();
    await page.waitForSelector('text=WCAG AA Contrast Audit');

    await page.locator('#theme-toggle-button').first().click();
    await page.getByRole('menuitem', { name: /^dark/i }).click();
    await page.waitForTimeout(400);
    await page.screenshot({
      path: path.join(ARTIFACT_DIR, 'design_system_dark_desktop.png'),
      fullPage: true,
    });

    await page.locator('#theme-toggle-button').first().click();
    await page.getByRole('menuitem', { name: /^light/i }).click();
    await page.waitForTimeout(400);
    await page.screenshot({
      path: path.join(ARTIFACT_DIR, 'design_system_light_desktop.png'),
      fullPage: true,
    });
  });
});
