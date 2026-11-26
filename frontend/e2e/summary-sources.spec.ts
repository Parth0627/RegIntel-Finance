import { test, expect, Page } from '@playwright/test';

/**
 * Fix 3: summary markers open an in-app popover built from stored value details.
 * No external link, no new tab, no window.open anywhere in the summary panel, the
 * comparison table or the At a glance cards. All API calls are mocked (recorded shapes).
 */

const AS_OF = '2026-11-25T00:00:00Z';
const inst = (id: string, symbol: string, name: string) => ({
  instrument_id: id, symbol, name, exchange: 'NSE', isin: `IN${symbol}000001`, sector: 'Energy',
  industry: 'Solar', size_bucket: 'MID', is_active: true,
});
const INSTRUMENTS = [inst('i1', 'AAA', 'Alpha Ltd'), inst('i2', 'BBB', 'Beta Ltd')];

const vo = (value: number, extra: object) => ({
  value, unit: 'INR', period: null, basis: null, as_of: AS_OF, evidence_ids: [], input_value_ids: [],
  quality_flags: [], reason: null, ...extra,
});

const COMPARE = {
  instruments: INSTRUMENTS.map((i) => ({ ...i, has_filing_evidence: i.instrument_id === 'i2', metric_coverage_pct: 100 })),
  metric_rows: [
    {
      metric_id: 'last_price', category: 'PRICE', tier: 'BEGINNER', plain_label: 'Last price', expert_label: 'Last price',
      direction: 'NEUTRAL', unit: 'INR', row_status: 'OK', explanation: 'Latest closing price.', leader: null,
      values: {
        i1: vo(100.5, { source_name: 'End-of-day price history (to 2026-11-25)', provenance_class: 'DERIVED' }),
        i2: vo(250, { source_name: 'Angel One market data', provenance_class: 'PROVIDER_REPORTED' }),
      },
    },
    {
      metric_id: 'net_profit_margin', category: 'PROFITABILITY', tier: 'BEGINNER', plain_label: 'Net profit margin',
      expert_label: 'Net profit margin', direction: 'HIGHER_FAVOURABLE', unit: 'PERCENT', row_status: 'OK',
      explanation: 'Profit per rupee of revenue.', leader: null,
      values: {
        i1: vo(8, { unit: 'PERCENT', period: 'FY2024', source_name: 'Illustrative (not real data)', provenance_class: 'SYNTHETIC', quality_flags: ['ILLUSTRATIVE'] }),
        i2: vo(12.4, { unit: 'PERCENT', period: 'FY2024', source_name: 'SEBI DRHP', provenance_class: 'FILING_VERIFIED', evidence_ids: ['ev-real-1'] }),
      },
    },
  ],
  warnings: [],
  legal_disclaimer: 'Educational information only.',
};

const ref = (id: string, metric_id: string, metric_name: string, instrument_id: string, company: string,
             display_value: string, source_name: string, provenance_class: string, extra: object = {}) => ({
  value_id: id, metric_id, metric_name, expert_label: metric_name, instrument_id, company, value: null,
  display_value, unit: null, period: null, as_of: AS_OF, source_name, provenance_class, evidence_ids: [],
  quality_flags: [], reason: null, ...extra,
});

const VALUE_REFS = {
  v1: ref('v1', 'last_price', 'Last price', 'i1', 'Alpha Ltd', '₹100.50', 'End-of-day price history (to 2026-11-25)', 'DERIVED'),
  v2: ref('v2', 'last_price', 'Last price', 'i2', 'Beta Ltd', '₹250.00', 'Angel One market data', 'PROVIDER_REPORTED'),
  v3: ref('v3', 'net_profit_margin', 'Net profit margin', 'i1', 'Alpha Ltd', '8.0 percent', 'Illustrative (not real data)', 'SYNTHETIC', { quality_flags: ['ILLUSTRATIVE'], period: 'FY2024' }),
  v4: ref('v4', 'net_profit_margin', 'Net profit margin', 'i2', 'Beta Ltd', '12.4 percent', 'SEBI DRHP', 'FILING_VERIFIED', { evidence_ids: ['ev-real-1'], period: 'FY2024' }),
};

const summary = (source_path: string, data_origin: string) => ({
  summary: {
    sections: [
      { key: 'headline', title: 'Headline', bullets: [{ text: 'Beta trades at a higher price than Alpha.', value_ids: ['v1', 'v2'], instrument_ids: [] }] },
      { key: 'what_stands_out', title: 'What stands out', bullets: [{ text: 'Beta reports a 12.4 percent margin; Alpha shows 8.0 percent (illustrative).', value_ids: ['v4', 'v3'], instrument_ids: [] }] },
    ],
    beginner_summary: [], expert_summary: [], data_gaps: [],
    lead_sentence: 'Beta has the higher price and margin.',
    simple_takeaways: [
      { text: 'Beta reports a 12.4 percent margin.', value_ids: ['v4'], metric_id: 'net_profit_margin' },
      { text: 'Beta last closed at ₹250.', value_ids: ['v2'], metric_id: 'last_price' },
    ],
    suggested_questions: [],
  },
  fact_pack_hash: 'test', generated_by: source_path === 'template' ? 'deterministic_template' : 'llm',
  source_path, model_id: 'test', prompt_version: 'v2', cached: false, as_of: AS_OF,
  disclaimer: 'Educational information only.', ai_notice: 'AI-written', data_origin,
  check_results: null, value_refs: VALUE_REFS,
});

const envelope = (data: unknown) => JSON.stringify({ schema_version: '1.0', status: 'ok', data, warnings: [], evidence_ids: [] });

async function setup(page: Page, source_path: string, data_origin: string, evidenceStatus = 200, patch: (s: any) => any = (s) => s) {
  await page.addInitScript(() => {
    (window as any).__openCalls = 0;
    window.open = (() => {
      (window as any).__openCalls += 1;
      return null;
    }) as any;
  });
  await page.route('**/v1/instruments/*', (r) => {
    const sym = decodeURIComponent(r.request().url().split('/').pop() || '');
    const found = INSTRUMENTS.find((i) => i.symbol === sym || i.instrument_id === sym);
    return r.fulfill({ status: found ? 200 : 404, contentType: 'application/json', body: envelope(found ?? null) });
  });
  await page.route('**/v1/compare', (r) => r.fulfill({ status: 200, contentType: 'application/json', body: envelope(COMPARE) }));
  await page.route('**/v1/compare/summary', (r) => r.fulfill({ status: 200, contentType: 'application/json', body: envelope(patch(summary(source_path, data_origin))) }));
  await page.route('**/v1/compare/prices**', (r) => r.fulfill({ status: 200, contentType: 'application/json', body: envelope({ range: '1Y', series: [], source: 'End-of-day price history' }) }));
  await page.route('**/v1/compare/shareholding**', (r) => r.fulfill({ status: 200, contentType: 'application/json', body: envelope({ items: [] }) }));
  await page.route('**/v1/market/status', (r) => r.fulfill({ status: 200, contentType: 'application/json', body: envelope({ market_open: false, market_status_text: 'Indian Markets Closed', prices_as_of: '2026-11-25', last_completed_trading_day: '2026-11-25', trading_days_behind: 0, is_stale: false, holiday_calendar_loaded: false, scheduler_enabled: false, now_ist: AS_OF, providers: [] }) }));
  await page.route('**/v1/evidence/ev-real-1', (r) =>
    evidenceStatus === 200
      ? r.fulfill({ status: 200, contentType: 'application/json', body: envelope({ evidence_id: 'ev-real-1', doc_id: 'd1', version_id: 'ver1', page: 7, quote: 'Net profit margin of 12.4% for FY2024.', section_path: 'Financial Information', document_title: 'Beta DRHP' }) })
      : r.fulfill({ status: 404, contentType: 'application/json', body: envelope(null) })
  );
  await page.route('**/v1/filings/**', (r) => r.fulfill({ status: 404, body: '' }));
  await page.goto('/compare?ids=AAA,BBB');
  await expect(page.getByTestId('ai-summary-panel')).toBeVisible({ timeout: 15000 });
}

async function assertNoExternalNavigation(page: Page) {
  for (const scope of ['ai-summary-panel', 'at-a-glance-section', 'comparison-table']) {
    const root = page.getByTestId(scope);
    if ((await root.count()) === 0) continue;
    await expect(root.locator('a[href^="http"], a[href^="//"]')).toHaveCount(0);
    await expect(root.locator('[target="_blank"]')).toHaveCount(0);
  }
  expect(await page.evaluate(() => (window as any).__openCalls)).toBe(0);
}

async function checkMarker(page: Page, vid: keyof typeof VALUE_REFS) {
  const r = VALUE_REFS[vid];
  const marker = page.getByTestId(`marker-${vid}`).first();
  await marker.click();
  const pop = page.getByTestId('value-popover');
  await expect(pop).toBeVisible();
  await expect(pop).toHaveAttribute('data-value-id', vid);
  await expect(pop.getByTestId('popover-metric')).toHaveText(r.metric_name);
  await expect(pop.getByTestId('popover-value')).toHaveText(r.display_value);
  await expect(pop.getByTestId('popover-company')).toHaveText(r.company);
  await expect(pop.getByTestId('popover-source')).toHaveText(r.source_name);
  await expect(pop.getByTestId('popover-asof')).toHaveText('2026-11-25');
  return pop;
}

for (const [label, source_path, data_origin] of [
  ['AI-written', 'groq', 'REAL'],
  ['template', 'template', 'REAL'],
  ['demo data', 'template', 'DEMO'],
] as const) {
  test(`${label}: Simple and Detailed markers open in-app popovers, no external links`, async ({ page }) => {
    await setup(page, source_path, data_origin);

    // Simple view
    await page.getByRole('button', { name: 'Simple', exact: true }).click();
    await assertNoExternalNavigation(page);
    let pop = await checkMarker(page, 'v2');
    await expect(pop.getByTestId('popover-provenance')).toHaveText('Provider data');
    await expect(pop.getByTestId('popover-note')).toHaveText('Provider data, not independently verified.');
    await expect(pop.getByTestId('popover-open-filing')).toHaveCount(0);
    await page.keyboard.press('Escape');
    await expect(page.getByTestId('value-popover')).toHaveCount(0);

    // Detailed view
    await page.getByRole('button', { name: 'Detailed', exact: true }).click();
    await assertNoExternalNavigation(page);
    for (const vid of ['v1', 'v2', 'v3', 'v4'] as const) {
      pop = await checkMarker(page, vid);
      await page.keyboard.press('Escape');
    }
    await assertNoExternalNavigation(page);
  });
}

test('filing-verified value: "Open in filing" opens the in-app evidence viewer', async ({ page }) => {
  await setup(page, 'template', 'REAL');
  await page.getByRole('button', { name: 'Detailed', exact: true }).click();
  const pop = await checkMarker(page, 'v4');
  await expect(pop.getByTestId('popover-provenance')).toHaveText('Verified from filing');
  await pop.getByTestId('popover-open-filing').click();
  const viewer = page.getByRole('dialog').filter({ hasText: 'Net profit margin of 12.4% for FY2024.' });
  await expect(viewer).toBeVisible();
  // Source PDF is not available (mocked 404): no dead link is offered
  await expect(page.getByTestId('evidence-open-pdf')).toHaveCount(0);
  await expect(page.getByTestId('evidence-pdf-unavailable')).toBeVisible();
  await assertNoExternalNavigation(page);
});

test('"Open in filing" is hidden when the evidence record does not load', async ({ page }) => {
  await setup(page, 'template', 'REAL', 404);
  await page.getByRole('button', { name: 'Detailed', exact: true }).click();
  const pop = await checkMarker(page, 'v4');
  await page.waitForTimeout(300);
  await expect(pop.getByTestId('popover-open-filing')).toHaveCount(0);
});

test('illustrative and provider values never claim verification; data sources are plain text', async ({ page }) => {
  await setup(page, 'template', 'REAL');
  await page.getByRole('button', { name: 'Detailed', exact: true }).click();
  const pop = await checkMarker(page, 'v3');
  await expect(pop.getByTestId('popover-provenance')).toHaveText('Illustrative');
  await expect(pop).not.toContainText('Verified');
  await page.keyboard.press('Escape');
  const sources = page.getByTestId('data-sources');
  await expect(sources).toContainText('Angel One market data');
  await expect(sources.locator('a, button')).toHaveCount(0);
  await expect(page.getByText('Provider feed')).toHaveCount(0);
});

const GAPS = [
  'Not applicable for banks and lenders: Enterprise Value to EBITDA, EBIT / Finance Costs and Debt-to-Equity.',
  'Not shown yet because no real data source is connected: Market Capitalization, Trailing P/E Ratio, Dividend Yield, Net Profit Margin, Revenue Growth and others.',
];

test('data gaps appear once: in the summary section, not repeated in a second box', async ({ page }) => {
  await setup(page, 'template', 'REAL', 200, (s) => {
    s.summary.data_gaps = GAPS;
    s.summary.sections.push({ key: 'not_available_or_applicable', title: 'Not Available or Not Applicable',
      bullets: GAPS.map((text) => ({ text, value_ids: [], instrument_ids: [] })) });
    return s;
  });
  await page.getByRole('button', { name: 'Detailed', exact: true }).click();
  const panel = page.getByTestId('ai-summary-panel');
  await expect(panel.getByText(GAPS[0], { exact: true })).toHaveCount(1);
  await expect(panel.getByText(GAPS[1], { exact: true })).toHaveCount(1);
  await expect(page.getByTestId('data-gaps-box')).toHaveCount(0);
  await expect(panel).not.toContainText('Parameter variance');
});

test('data gaps box is shown when the summary has no gap section', async ({ page }) => {
  await setup(page, 'groq', 'REAL', 200, (s) => {
    s.summary.data_gaps = GAPS;
    return s;
  });
  await page.getByRole('button', { name: 'Detailed', exact: true }).click();
  await expect(page.getByTestId('data-gaps-box')).toBeVisible();
  await expect(page.getByTestId('ai-summary-panel').getByText(GAPS[0], { exact: true })).toHaveCount(1);
});
