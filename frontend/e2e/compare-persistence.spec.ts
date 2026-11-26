import { test, expect, Page } from '@playwright/test';

/**
 * The Compare selection survives moving to another page and back through the top bar,
 * until the user removes the stocks.
 */

const chips = (page: Page) => page.getByRole('button', { name: /^Remove / });

test.describe('Compare keeps its selection across pages', () => {
  test.use({ viewport: { width: 1440, height: 900 } });

  test('selection returns after visiting Financial Terms, and stays cleared once removed', async ({ page }) => {
    await page.goto('/compare?ids=TCS,INFY');
    await expect(chips(page)).toHaveCount(2, { timeout: 20000 });

    // Leave for the chatbot, then come back through the top bar (plain /compare, no ids)
    await page.getByTestId('nav-item-terms').click();
    await expect(page).toHaveURL(/\/terms/);
    await page.getByTestId('nav-item-compare').click();
    await expect(chips(page)).toHaveCount(2, { timeout: 20000 });
    await expect(page).toHaveURL(/ids=TCS(,|%2C)INFY/);

    // A full reload keeps it too
    await page.goto('/compare');
    await expect(chips(page)).toHaveCount(2, { timeout: 20000 });

    // Removing the stocks is remembered as well
    await page.getByRole('button', { name: 'Remove TCS' }).click();
    await page.getByRole('button', { name: 'Remove INFY' }).click();
    await expect(chips(page)).toHaveCount(0);
    await page.getByTestId('nav-item-home').click();
    await page.getByTestId('nav-item-compare').click();
    await page.waitForTimeout(1500);
    await expect(chips(page)).toHaveCount(0);
  });
});
