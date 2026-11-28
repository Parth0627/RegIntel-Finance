import { test, expect, Page } from '@playwright/test';

/**
 * Compare never shows made-up numbers:
 * - At a Glance cards with no real value for any stock show "Not available yet" (no bars)
 * - partly available cards name the stocks without a value
 * - the comparison table moves rows with no verified source into one collapsed group
 * - the ownership tab shows the backend notice instead of default-filled percentages
 * All API calls are mocked with recorded shapes.
 */

const AS_OF = '2026-11-25T00:00:00Z';
const inst = (id: string, symbol: string, name: string) => ({
  instrument_id: id, symbol, name, exchange: 'NSE', isin: '', sector: 'Power and renewables',
  industry: 'Capital Goods', size_bucket: 'SMALL', is_active: true,
});
const INSTRUMENTS = [inst('i1', 'AAA', 'Alpha Ltd'), inst('i2', 'BBB', 'Beta Ltd')];

const base = { unit: 'PERCENT', period: null, basis: null, as_of: AS_OF, evidence_ids: [], input_value_ids: [], reason: null };
const notYet = (unit = 'PERCENT') => ({
  ...base, unit, value: null, source_name: 'Not available yet', provenance_class: 'DERIVED',
  quality_flags: ['MISSING', 'NOT_YET_SOURCED'], reason: 'No verified source is connected for this metric yet.',
});
const row = (metric_id: string, category: string, label: string, values: object, row_status = 'OK') => ({
  metric_id, category, tier: 'BEGINNER', plain_label: label, expert_label: label, direction: 'NEUTRAL',
  unit: 'PERCENT', row_status, explanation: label, leader: null, values,
});

const COMPARE = {
  instruments: INSTRUMENTS.map((i) => ({ ...i, has_filing_evidence: i.instrument_id === 'i1', metric_coverage_pct: 50 })),
  metric_rows: [
    row('last_price', 'Market & Price', 'Last price', {
      i1: { ...base, unit: 'INR', value: 100, source_name: 'End-of-day price history', provenance_class: 'DERIVED', quality_flags: [] },
      i2: { ...base, unit: 'INR', value: 200, source_name: 'End-of-day price history', provenance_class: 'DERIVED', quality_flags: [] },
    }),
    row('market_cap', 'Market & Price', 'Company Size (Market Cap)', { i1: notYet('INR_CRORE'), i2: notYet('INR_CRORE') }, 'UNAVAILABLE'),
    row('pe_trailing', 'Valuation', 'P/E', { i1: notYet('RATIO'), i2: notYet('RATIO') }, 'UNAVAILABLE'),
    row('net_profit_margin', 'Profitability & Returns', 'Net Profit Margin', {
      i1: { ...base, value: 11.2, period: 'FY2024', source_name: 'Calculated from DRHP figures (FY2024)', provenance_class: 'DERIVED', quality_flags: [] },
      i2: notYet(),
    }, 'PARTIAL'),
    row('promoter_holding', 'Shareholding & Governance', 'Promoter Holding', { i1: notYet(), i2: notYet() }, 'UNAVAILABLE'),
  ],
  warnings: [],
  legal_disclaimer: 'Educational information only.',
};

const NOTICE = 'Shareholding is not connected yet. It will come from each company\'s shareholding pattern in its annual report (as at 31 March 2026).';
const SHAREHOLDING = {
  notice: NOTICE,
  items: INSTRUMENTS.map((i) => ({
    instrument_id: i.instrument_id, symbol: i.symbol, name: i.name, quarter_end: null,
    promoter_pct: notYet(), fii_pct: notYet(), dii_pct: notYet(), public_pct: notYet(), pledged_pct: notYet(),
    num_shareholders: notYet('COUNT'),
  })),
};

const envelope = (data: unknown) => JSON.stringify({ schema_version: '1.0', status: 'ok', data, warnings: [], evidence_ids: [] });

async function setup(page: Page) {
  await page.route('**/v1/instruments/*', (r) => {
    const sym = decodeURIComponent(r.request().url().split('/').pop() || '');
    const found = INSTRUMENTS.find((i) => i.symbol === sym || i.instrument_id === sym);
    return r.fulfill({ status: found ? 200 : 404, contentType: 'application/json', body: envelope(found ?? null) });
  });
  await page.route('**/v1/compare', (r) => r.fulfill({ status: 200, contentType: 'application/json', body: envelope(COMPARE) }));
  await page.route('**/v1/compare/summary', (r) => r.fulfill({ status: 503, contentType: 'application/json', body: envelope(null) }));
  await page.route('**/v1/compare/prices**', (r) => r.fulfill({ status: 200, contentType: 'application/json', body: envelope({ points: [], notes: [] }) }));
  await page.route('**/v1/compare/shareholding**', (r) => r.fulfill({ status: 200, contentType: 'application/json', body: envelope(SHAREHOLDING) }));
  await page.route('**/v1/market/status', (r) => r.fulfill({ status: 200, contentType: 'application/json', body: envelope({ market_open: false, market_status_text: 'Indian Markets Closed', prices_as_of: '2026-11-25', last_completed_trading_day: '2026-11-25', trading_days_behind: 0, is_stale: false, holiday_calendar_loaded: false, scheduler_enabled: false, now_ist: AS_OF, providers: [] }) }));
  await page.goto('/compare?ids=AAA,BBB');
  await expect(page.getByTestId('at-a-glance-section')).toBeVisible({ timeout: 15000 });
}

test.describe('Compare: not available yet instead of made-up numbers', () => {
  test.beforeEach(async ({ page }) => setup(page));

  test('cards with no real values show "Not available yet" and no bars', async ({ page }) => {
    for (const card of ['card-how-big', 'card-pe-ratio', 'card-ownership']) {
      const c = page.getByTestId(card);
      await expect(c.getByTestId('card-not-available')).toBeVisible();
      // no figures at all: no decimals, no crore amounts, no percentages
      await expect(c).not.toContainText(/\d+\.\d/);
      await expect(c).not.toContainText(/₹[0-9,]{2,}/); // the P/E title says '₹1', which is fine
      await expect(c).not.toContainText('%');
    }
  });

  test('a partly available card shows the real value and names the stock without one', async ({ page }) => {
    const margin = page.getByTestId('card-net-margin');
    await expect(margin.getByTestId('card-not-available')).toHaveCount(0);
    await expect(margin).toContainText('AAA');
    await expect(margin).toContainText('FY2024, from company filings');
    await expect(margin).toContainText('Not available yet for BBB');
  });

  test('table moves unsourced rows into one collapsed group', async ({ page }) => {
    await page.getByRole('button', { name: /See every number/ }).click();
    const table = page.getByTestId('comparison-table');
    const group = table.getByTestId('not-yet-group');
    await expect(group).toContainText('Not available yet');
    await expect(group).toContainText('(3 metrics)');
    await expect(table).not.toContainText('Company Size (Market Cap)');
    await group.click();
    await expect(table).toContainText('Company Size (Market Cap)');
    // the partly available row stays in its own category
    await expect(table).toContainText('Net Profit Margin');
  });

  test('ownership tab shows the notice instead of default percentages', async ({ page }) => {
    await page.getByRole('button', { name: 'Shareholding Distribution' }).click();
    const box = page.getByTestId('shareholding-not-available');
    await expect(box).toBeVisible();
    await expect(box).toContainText('not connected yet');
  });
});
