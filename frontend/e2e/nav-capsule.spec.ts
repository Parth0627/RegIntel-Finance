import { test, expect } from '@playwright/test';

/**
 * Stage UI-2a: the customer top navigation is one capsule with six items, responsive
 * labels, aria-current on the active (also nested) route, scroll arrows below 1100 px
 * and a menu button below 768 px. Presentation only: routes are unchanged.
 */

const SHORT = ['Home', 'Markets', 'Companies', 'Compare', 'Terms', 'Portfolio'];
const FULL = ['Home', 'Market Overview', 'Company Intelligence', 'Compare & Ask', 'Financial Terms', 'Virtual Portfolio'];

test.describe('Customer navigation capsule', () => {
  test('all six items sit inside one capsule with short labels at 1280 px', async ({ page }) => {
    await page.setViewportSize({ width: 1280, height: 900 });
    await page.goto('/markets');
    const capsule = page.getByTestId('nav-capsule');
    await expect(capsule).toBeVisible();
    const items = capsule.locator('li button');
    await expect(items).toHaveCount(6);
    expect((await items.allInnerTexts()).map((t) => t.trim())).toEqual(SHORT);
    const box = await capsule.boundingBox();
    expect(Math.round(box!.height)).toBe(48);
  });

  test('full labels from 1360 px, on one line', async ({ page }) => {
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto('/markets');
    const items = page.getByTestId('nav-capsule').locator('li button');
    await expect(items).toHaveCount(FULL.length); // wait for the session check to finish
    expect((await items.allInnerTexts()).map((t) => t.trim())).toEqual(FULL);
    for (const b of await items.all()) {
      expect(Math.round((await b.boundingBox())!.height)).toBe(40);
    }
  });

  test('active item has aria-current, also on nested routes', async ({ page }) => {
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto('/compare?ids=TCS,INFY');
    await expect(page.getByTestId('nav-item-compare')).toHaveAttribute('aria-current', 'page');
    await expect(page.locator('[data-testid="nav-capsule"] [aria-current="page"]')).toHaveCount(1);
    await page.goto('/stock/TCS');
    await expect(page.getByTestId('nav-item-markets')).toHaveAttribute('aria-current', 'page');
  });

  test('keyboard: Enter on a focused item navigates', async ({ page }) => {
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto('/markets');
    await page.getByTestId('nav-item-terms').focus();
    await page.keyboard.press('Enter');
    await expect(page).toHaveURL(/\/terms/);
    await expect(page.getByTestId('nav-item-terms')).toHaveAttribute('aria-current', 'page');
  });

  test('below 1100 px the capsule scrolls with arrow buttons', async ({ page }) => {
    await page.setViewportSize({ width: 880, height: 768 });
    await page.goto('/');
    const right = page.getByRole('button', { name: 'Scroll navigation right' });
    await expect(right).toBeVisible();
    await right.click();
    await expect(page.getByRole('button', { name: 'Scroll navigation left' })).toBeVisible();
  });

  test('below 768 px a menu button opens the same items', async ({ page }) => {
    await page.setViewportSize({ width: 700, height: 900 });
    await page.goto('/markets');
    await expect(page.getByTestId('nav-capsule')).toBeHidden();
    await page.getByTestId('nav-menu-button').click();
    const menu = page.locator('#mobile-nav');
    await expect(menu.locator('li button')).toHaveCount(6);
    await expect(menu.getByRole('button', { name: 'Market Overview' })).toHaveAttribute('aria-current', 'page');
  });

  test('no demo auth chip and no admin links in the customer DOM', async ({ page }) => {
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto('/markets');
    await expect(page.getByTestId('header-sign-in').or(page.getByTestId('avatar-menu-button'))).toBeVisible();
    await expect(page.getByTestId('demo-auth-chip')).toHaveCount(0);
    expect(await page.locator('a[href*="/admin"]').count()).toBe(0);
    const body = await page.locator('body').innerText();
    for (const t of ['Review Queue', 'Coverage Matrix', 'System Health']) expect(body).not.toContain(t);
  });
});
