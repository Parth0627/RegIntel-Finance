import { test, expect, Page } from '@playwright/test';

/**
 * Fix 2: the status bar must show real freshness from GET /v1/market/status.
 * The status endpoint is mocked here (recorded shape); no backend refresh or network calls.
 */

const baseStatus = {
  now_ist: '2026-11-26T18:00+05:30',
  market_open: false,
  market_status_text: 'Indian Markets Closed',
  last_completed_trading_day: '2026-11-26',
  holiday_calendar_loaded: false,
  scheduler_enabled: true,
};

const chip = (name: string, label: string, role: string, state: string, reason: string) => ({
  name,
  label,
  role,
  state,
  reason,
  configured: state !== 'grey',
  last_run_at: null,
  last_run_ok: null,
  last_rows: null,
  last_error: null,
  last_success_at: null,
});

async function mockStatus(page: Page, data: object) {
  await page.route('**/v1/market/status', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ schema_version: '1.0', status: 'ok', data, warnings: [], evidence_ids: [] }),
    })
  );
}

test.describe('Market status bar shows real freshness', () => {
  test('stale prices: banner, "Prices as of" date and amber/grey chips', async ({ page }) => {
    await mockStatus(page, {
      ...baseStatus,
      prices_as_of: '2026-11-20',
      trading_days_behind: 4,
      is_stale: true,
      providers: [
        chip('angel', 'Angel One (Direct)', 'primary', 'amber', 'Last run failed: login_failed'),
        chip('yfinance', 'Yahoo Finance (unofficial)', 'fallback', 'grey', "Disabled (MARKET_DATA_FALLBACK is not 'yfinance')"),
      ],
    });
    await page.goto('/markets');
    await expect(page.getByTestId('prices-as-of')).toHaveText('2026-11-20');
    await expect(page.getByTestId('stale-data-banner')).toContainText('4 trading days behind');
    await expect(page.getByTestId('market-session')).toHaveText('Indian Markets Closed');
    await expect(page.getByTestId('chip-angel')).toHaveAttribute('data-state', 'amber');
    await expect(page.getByTestId('chip-angel')).toHaveAttribute('title', /login_failed/);
    await expect(page.getByTestId('chip-yfinance')).toHaveAttribute('data-state', 'grey');
    await expect(page.getByTestId('chip-yfinance')).toContainText('Yahoo Finance (unofficial)');
    // No hardcoded legacy values
    await expect(page.getByText('2026-11-13')).toHaveCount(0);
    await expect(page.getByText('Last EOD Settlement')).toHaveCount(0);
  });

  test('fresh prices: no banner and green primary chip', async ({ page }) => {
    await mockStatus(page, {
      ...baseStatus,
      prices_as_of: '2026-11-26',
      trading_days_behind: 0,
      is_stale: false,
      providers: [
        chip('angel', 'Angel One (Direct)', 'primary', 'green', 'Up to date for the last completed trading day'),
        chip('yfinance', 'Yahoo Finance (unofficial)', 'fallback', 'amber', 'Never run'),
      ],
    });
    await page.goto('/markets');
    await expect(page.getByTestId('prices-as-of')).toHaveText('2026-11-26');
    await expect(page.getByTestId('stale-data-banner')).toHaveCount(0);
    await expect(page.getByTestId('chip-angel')).toHaveAttribute('data-state', 'green');
  });
});
