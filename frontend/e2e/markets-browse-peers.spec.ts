import { test, expect, Page } from '@playwright/test';

/**
 * Market Overview "Browse by Sector and Size":
 * - shared sector groups in the sector dropdown
 * - filing badges only on stocks with verified facts from their own filings
 * - "With filing data only" filter
 * - Compare opens the stock together with up to two peers from the same sector
 * The instruments endpoint is mocked with a recorded shape; nothing else is stubbed.
 */

const inst = (
  symbol: string,
  name: string,
  sector_group: string,
  size_bucket: string,
  filing: string[] = [],
) => ({
  instrument_id: `id-${symbol}`,
  symbol,
  exchange: 'NSE',
  isin: '',
  name,
  sector: null,
  industry: null,
  size_bucket,
  is_active: true,
  sector_group,
  registry_company: filing.length ? name : null,
  has_filing_data: filing.length > 0,
  filing_types: filing,
  filing_labels: filing.map((f) => (f === 'ANNUAL_REPORT' ? 'Annual report' : f)),
  verified_fact_count: filing.length ? 2 : 0,
});

const INSTRUMENTS = [
  inst('NIFTY 50', 'NIFTY 50 Index', 'Other', 'UNKNOWN'),
  inst('HDFCBANK', 'HDFC Bank Ltd.', 'Banking', 'LARGE', ['ANNUAL_REPORT']),
  inst('ICICIBANK', 'ICICI Bank Ltd.', 'Banking', 'LARGE', ['ANNUAL_REPORT']),
  inst('AXISBANK', 'Axis Bank Ltd.', 'Banking', 'LARGE', ['ANNUAL_REPORT']),
  inst('KVB', 'Karur Vysya Bank Ltd.', 'Banking', 'SMALL'),
  inst('WAAREEENER', 'Waaree Energies Limited', 'Power and renewables', 'SMALL', ['DRHP']),
  inst('PREMIERENE', 'Premier Energies Limited', 'Power and renewables', 'SMALL', ['DRHP']),
  inst('SUZLON', 'Suzlon Energy Ltd.', 'Power and renewables', 'SMALL'),
  inst('TATACAP', 'Tata Capital Limited', 'NBFCs and other financials', 'UNKNOWN', ['ANNUAL_REPORT']),
];

async function mockInstruments(page: Page) {
  await page.route('**/v1/instruments?*', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        schema_version: '1.0',
        status: 'ok',
        data: INSTRUMENTS,
        warnings: [],
        evidence_ids: [],
      }),
    }),
  );
}

test.describe('Market Overview: browse by sector with filing badges and peers', () => {
  test.beforeEach(async ({ page }) => {
    await mockInstruments(page);
    await page.goto('/markets');
    await expect(page.getByTestId('browse-card').first()).toBeVisible({ timeout: 20000 });
  });

  test('index rows are hidden and sectors use the shared groups', async ({ page }) => {
    await expect(page.locator('[data-testid="browse-card"][data-symbol="NIFTY 50"]')).toHaveCount(0);
    await expect(page.getByTestId('browse-card')).toHaveCount(8);
    const options = await page.locator('select').filter({ hasText: 'All Sectors' }).locator('option').allTextContents();
    expect(options).toEqual([
      'All Sectors (3)',
      'Banking (4)',
      'NBFCs and other financials (1)',
      'Power and renewables (3)',
    ]);
  });

  test('filing badge appears only where verified filing facts exist, with the document type', async ({ page }) => {
    await expect(page.getByTestId('filing-badge')).toHaveCount(6);
    const waaree = page.locator('[data-testid="browse-card"][data-symbol="WAAREEENER"]');
    await expect(waaree.getByTestId('filing-badge')).toContainText('DRHP');
    const tatacap = page.locator('[data-testid="browse-card"][data-symbol="TATACAP"]');
    await expect(tatacap.getByTestId('filing-badge')).toContainText('Annual report');
    await expect(tatacap).toContainText('SIZE N/A');
    const kvb = page.locator('[data-testid="browse-card"][data-symbol="KVB"]');
    await expect(kvb.getByTestId('filing-badge')).toHaveCount(0);
  });

  test('"With filing data only" keeps just the companies with filing data', async ({ page }) => {
    await page.getByTestId('filing-filter').check();
    await expect(page.getByTestId('browse-card')).toHaveCount(6);
    await expect(page.getByTestId('browse-count')).toHaveText('Showing 6 stocks');
  });

  test('Compare opens the stock with two same-sector peers, same size first', async ({ page }) => {
    const btn = page.locator('[data-testid="browse-card"][data-symbol="HDFCBANK"]').getByTestId('compare-peers-btn');
    await expect(btn).toHaveAttribute('title', 'Compare with sector peers: AXISBANK, ICICIBANK');
    await btn.click();
    await expect(page).toHaveURL(/\/compare\?ids=/);
    const ids = new URL(page.url()).searchParams.get('ids');
    expect(ids).toBe('HDFCBANK,AXISBANK,ICICIBANK');
  });

  test('peers come only from the 33-company set', async ({ page }) => {
    // SUZLON is in the same sector but has no filing data, so it is never offered as a peer
    const btn = page.locator('[data-testid="browse-card"][data-symbol="WAAREEENER"]').getByTestId('compare-peers-btn');
    await expect(btn).toHaveAttribute('title', 'Compare with sector peers: PREMIERENE');
  });

  test('stocks outside the 33-company set have no Compare button', async ({ page }) => {
    for (const sym of ['SUZLON', 'KVB']) {
      const card = page.locator(`[data-testid="browse-card"][data-symbol="${sym}"]`);
      await expect(card.getByTestId('compare-peers-btn')).toHaveCount(0);
      await expect(card.getByRole('button', { name: 'View Stock' })).toBeVisible();
    }
  });

  test('a stock alone in its sector opens Compare by itself', async ({ page }) => {
    const btn = page.locator('[data-testid="browse-card"][data-symbol="TATACAP"]').getByTestId('compare-peers-btn');
    await expect(btn).toHaveAttribute('title', 'Open in Stock Comparison');
  });
});
