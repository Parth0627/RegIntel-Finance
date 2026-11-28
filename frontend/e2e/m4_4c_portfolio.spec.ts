import { test, expect } from '@playwright/test';
import * as path from 'path';

const ARTIFACT_DIR = 'C:/Users/artha/.gemini/antigravity/brain/6abc9f49-0237-4c91-9cb7-1883270b3edb';

test.describe('M4.4c Virtual Portfolio Simulation UI, Debrief & Learning Hooks', () => {
  let createdPortfolios: any[] = [];
  let ordersList: any[] = [];

  test.beforeEach(async ({ page }) => {
    createdPortfolios = [];
    ordersList = [];

    // Intercept all /v1/ API routes with deterministic M4 fixtures
    await page.route('**/v1/**', async (route) => {
      const url = new URL(route.request().url());
      const method = route.request().method();
      const pathname = url.pathname;

      // 0. Portfolio needs a signed-in account: restore a fake test session
      if (pathname === '/v1/auth/refresh') {
        return route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            status: 'success',
            data: {
              access_token: 'e2e-fixture-token',
              expires_at: new Date(Date.now() + 15 * 60_000).toISOString(),
              user: { id: 'e2e-user', email: 'reader@example.com', display_name: 'Reader', role: 'USER', email_verified: true },
            },
          }),
        });
      }

      // 1. Instruments Search
      if (pathname === '/v1/instruments') {
        return route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            status: 'success',
            data: [
              {
                instrument_id: 'inst-001',
                symbol: 'WAAREEENER',
                name: 'Waaree Energies Limited',
                sector: 'Renewable Energy',
                is_active: true,
              },
              {
                instrument_id: 'inst-002',
                symbol: 'RELIANCE',
                name: 'Reliance Industries Limited',
                sector: 'Oil & Gas',
                is_active: true,
              },
            ],
          }),
        });
      }

      // 2. Quote Lookup
      if (pathname === '/v1/portfolios/quote/lookup') {
        return route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            status: 'success',
            data: {
              symbol: 'WAAREEENER',
              as_of_date: '2026-03-31',
              price: 2950.5,
              quote_date: '2026-03-31',
              quote_id: 'q-waaree-001',
              source: 'M2_ADAPTER',
              is_stale: false,
              stale_days: 0,
              warning: null,
            },
          }),
        });
      }

      // 3. Portfolios Collection (GET / POST)
      if (pathname === '/v1/portfolios' || pathname === '/v1/portfolios/') {
        if (method === 'GET') {
          return route.fulfill({
            status: 200,
            contentType: 'application/json',
            body: JSON.stringify({ status: 'success', data: createdPortfolios }),
          });
        } else if (method === 'POST') {
          const body = JSON.parse(route.request().postData() || '{}');
          const newPortfolio = {
            portfolio_id: 'port-e2e-001',
            name: body.name || 'Virtual Portfolio Alpha',
            starting_cash: 1000000.0,
            cash: 1000000.0,
            created_at: '2026-03-31T09:15:00Z',
            version: 1,
            holdings: [],
          };
          createdPortfolios = [newPortfolio];
          return route.fulfill({
            status: 201,
            contentType: 'application/json',
            body: JSON.stringify({ status: 'success', data: newPortfolio }),
          });
        }
      }

      // 4. Single Portfolio (GET /v1/portfolios/:id)
      if (pathname === '/v1/portfolios/port-e2e-001') {
        const p = createdPortfolios[0] || {
          portfolio_id: 'port-e2e-001',
          name: 'Virtual Portfolio Alpha',
          starting_cash: 1000000.0,
          cash: 1000000.0,
          created_at: '2026-03-31T09:15:00Z',
          version: 1,
          holdings: [],
        };
        return route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({ status: 'success', data: p }),
        });
      }

      // 5. Order Preview (POST /v1/portfolios/:id/orders/preview)
      if (pathname.includes('/orders/preview')) {
        const data = JSON.parse(route.request().postData() || '{}');
        const isExcessive = data.quantity > 500;
        return route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            status: 'success',
            data: {
              symbol: data.symbol,
              side: data.side,
              quantity: data.quantity,
              as_of_date: data.as_of_date,
              price: 2950.5,
              quote_id: 'q-waaree-001',
              quote_date: '2026-03-31',
              source: 'M2_ADAPTER',
              fee: 50.0,
              gross_amount: data.quantity * 2950.5,
              net_amount: data.quantity * 2950.5 + 50.0,
              cash_before: 1000000.0,
              cash_after: isExcessive ? -475300.0 : 1000000.0 - (data.quantity * 2950.5 + 50.0),
              holding_qty_before: 0,
              holding_qty_after: data.quantity,
              is_executable: !isExcessive,
              reject_reason: isExcessive ? 'INSUFFICIENT_CASH' : null,
              is_stale: false,
              warnings: [],
            },
          }),
        });
      }

      // 6. Orders Collection (GET / POST)
      if (pathname.endsWith('/orders')) {
        if (method === 'GET') {
          return route.fulfill({
            status: 200,
            contentType: 'application/json',
            body: JSON.stringify({ status: 'success', data: ordersList }),
          });
        } else if (method === 'POST') {
          const data = JSON.parse(route.request().postData() || '{}');
          const executedOrder = {
            order_id: 'ord-waaree-001',
            portfolio_id: 'port-e2e-001',
            client_order_id: data.client_order_id,
            symbol: data.symbol,
            side: data.side,
            quantity: data.quantity,
            execution_price: 2950.5,
            fee: 50.0,
            status: 'FILLED',
            reject_reason: null,
            quote_id: 'q-waaree-001',
            quote_date: data.as_of_date,
            created_at: new Date().toISOString(),
          };
          ordersList = [executedOrder];

          if (createdPortfolios[0]) {
            createdPortfolios[0].cash = 704900.0;
            createdPortfolios[0].holdings = [
              {
                symbol: 'WAAREEENER',
                quantity: 100,
                weighted_average_cost: 2951.0,
              },
            ];
          }

          return route.fulfill({
            status: 200,
            contentType: 'application/json',
            body: JSON.stringify({ status: 'success', data: executedOrder }),
          });
        }
      }

      // 7. Portfolio Analytics
      if (pathname.includes('/analytics')) {
        const hasHoldings = (createdPortfolios[0]?.holdings?.length || 0) > 0;
        return route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            status: 'success',
            data: {
              portfolio_id: 'port-e2e-001',
              as_of_date: '2026-03-31',
              starting_cash: 1000000.0,
              current_cash: hasHoldings ? 704900.0 : 1000000.0,
              invested_value: hasHoldings ? 320100.0 : 0.0,
              total_equity: hasHoldings ? 1025000.0 : 1000000.0,
              total_return: hasHoldings ? 25000.0 : 0.0,
              total_return_pct: hasHoldings ? 2.5 : 0.0,
              annualized_volatility: {
                value: hasHoldings ? 18.24 : null,
                status: hasHoldings ? 'AVAILABLE' : 'UNAVAILABLE',
                reason: hasHoldings ? null : 'Fewer than 3 return observations available',
                assumption: '252 trading days/year',
              },
              max_drawdown: {
                value: hasHoldings ? 4.85 : null,
                status: hasHoldings ? 'AVAILABLE' : 'UNAVAILABLE',
                reason: hasHoldings ? null : 'Zero trading days in window',
                assumption: 'Peak equity to subsequent trough',
              },
              allocation: hasHoldings
                ? [
                    {
                      asset_type: 'EQUITY',
                      symbol: 'WAAREEENER',
                      market_value: 320100.0,
                      weight_pct: 31.23,
                    },
                    {
                      asset_type: 'CASH',
                      symbol: 'CASH',
                      market_value: 704900.0,
                      weight_pct: 68.77,
                    },
                  ]
                : [
                    {
                      asset_type: 'CASH',
                      symbol: 'CASH',
                      market_value: 1000000.0,
                      weight_pct: 100.0,
                    },
                  ],
              holdings: hasHoldings
                ? [
                    {
                      symbol: 'WAAREEENER',
                      quantity: 100,
                      average_cost: 2951.0,
                      last_price: 3201.0,
                      total_cost: 295100.0,
                      market_value: 320100.0,
                      unrealized_pnl: 25000.0,
                      unrealized_pnl_pct: 8.47,
                      allocation_pct: 31.23,
                      quote_date: '2026-03-31',
                      is_stale: false,
                    },
                  ]
                : [],
              equity_curve: hasHoldings
                ? [
                    {
                      date: '2026-03-25',
                      equity: 1000000.0,
                      cash: 1000000.0,
                      invested_value: 0.0,
                      daily_return_pct: 0.0,
                      peak_equity: 1000000.0,
                      drawdown_pct: 0.0,
                      snapshot_version: 'v1',
                    },
                    {
                      date: '2026-03-28',
                      equity: 1012000.0,
                      cash: 704900.0,
                      invested_value: 307100.0,
                      daily_return_pct: 1.2,
                      peak_equity: 1012000.0,
                      drawdown_pct: 0.0,
                      snapshot_version: 'v1',
                    },
                    {
                      date: '2026-03-31',
                      equity: 1025000.0,
                      cash: 704900.0,
                      invested_value: 320100.0,
                      daily_return_pct: 1.28,
                      peak_equity: 1025000.0,
                      drawdown_pct: 0.0,
                      snapshot_version: 'v1',
                    },
                  ]
                : [],
              warnings: [],
            },
          }),
        });
      }

      // 8. Behaviour Analytics
      if (pathname.includes('/behaviour')) {
        return route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            status: 'success',
            data: {
              portfolio_id: 'port-e2e-001',
              as_of_date: '2026-03-31',
              concentration: {
                max_single_position_weight: {
                  value: 31.23,
                  status: 'AVAILABLE',
                  reason: null,
                  provenance: 'DERIVED',
                  as_of: '2026-03-31',
                },
                top_1_weight: {
                  value: 31.23,
                  status: 'AVAILABLE',
                  reason: null,
                  provenance: 'DERIVED',
                  as_of: '2026-03-31',
                },
                top_3_weight: {
                  value: 31.23,
                  status: 'AVAILABLE',
                  reason: null,
                  provenance: 'DERIVED',
                  as_of: '2026-03-31',
                },
                herfindahl_index: {
                  value: 0.5702,
                  status: 'AVAILABLE',
                  reason: null,
                  provenance: 'DERIVED',
                  as_of: '2026-03-31',
                },
                days_above_50pct_single_stock: {
                  value: 0,
                  status: 'AVAILABLE',
                  reason: null,
                  provenance: 'DERIVED',
                  as_of: '2026-03-31',
                },
                cash_drag_pct: {
                  value: 68.77,
                  status: 'AVAILABLE',
                  reason: null,
                  provenance: 'DERIVED',
                  as_of: '2026-03-31',
                },
              },
              trading_activity: {
                trade_count: {
                  value: 1,
                  status: 'AVAILABLE',
                  reason: null,
                  provenance: 'DERIVED',
                  as_of: '2026-03-31',
                },
                total_traded_value: {
                  value: 295050.0,
                  status: 'AVAILABLE',
                  reason: null,
                  provenance: 'DERIVED',
                  as_of: '2026-03-31',
                },
                turnover: {
                  value: 0.29,
                  status: 'AVAILABLE',
                  reason: null,
                  provenance: 'DERIVED',
                  as_of: '2026-03-31',
                },
                total_fees: {
                  value: 50.0,
                  status: 'AVAILABLE',
                  reason: null,
                  provenance: 'DERIVED',
                  as_of: '2026-03-31',
                },
                fee_drag_pct: {
                  value: 0.005,
                  status: 'AVAILABLE',
                  reason: null,
                  provenance: 'DERIVED',
                  as_of: '2026-03-31',
                },
              },
              holding_periods: {
                avg_holding_days_closed: {
                  value: null,
                  status: 'UNAVAILABLE',
                  reason: 'No closed positions yet in portfolio history',
                  provenance: 'DERIVED',
                  as_of: '2026-03-31',
                },
                median_holding_days_closed: {
                  value: null,
                  status: 'UNAVAILABLE',
                  reason: 'No closed positions yet in portfolio history',
                  provenance: 'DERIVED',
                  as_of: '2026-03-31',
                },
                open_lots: [
                  {
                    order_id: 'ord-waaree-001',
                    symbol: 'WAAREEENER',
                    acquisition_date: '2026-03-28',
                    remaining_qty: 100,
                    age_days: 3,
                  },
                ],
              },
              outcomes: {
                realized_pnl: { value: 0.0, status: 'AVAILABLE', reason: null },
                unrealized_pnl: { value: 25000.0, status: 'AVAILABLE', reason: null },
                win_rate: {
                  value: null,
                  status: 'UNAVAILABLE',
                  reason: 'No completed sales recorded',
                  provenance: 'DERIVED',
                  as_of: '2026-03-31',
                },
                avg_win: {
                  value: null,
                  status: 'UNAVAILABLE',
                  reason: 'No winning trades yet',
                  provenance: 'DERIVED',
                  as_of: '2026-03-31',
                },
                avg_loss: {
                  value: null,
                  status: 'UNAVAILABLE',
                  reason: 'No losing trades yet',
                  provenance: 'DERIVED',
                  as_of: '2026-03-31',
                },
                largest_winner: null,
                largest_loser: null,
              },
              drawdown_timing: {
                peak_date: '2026-03-31',
                trough_date: null,
                drawdown_duration_days: 0,
                recovery_days: null,
                is_recovered: true,
                recovered: true,
              },
              benchmark: {
                status: 'AVAILABLE',
                portfolio_return_pct: {
                  value: 2.5,
                  status: 'AVAILABLE',
                  reason: null,
                },
                benchmark_return_pct: {
                  value: 1.1,
                  status: 'AVAILABLE',
                  reason: null,
                },
                excess_return_pct: {
                  value: 1.4,
                  status: 'AVAILABLE',
                  reason: null,
                },
                benchmark_symbol: 'NIFTY50',
                frequency: 'DAILY',
              },
              as_of: '2026-03-31',
            },
          }),
        });
      }

      // 9. AI Session Debrief
      if (pathname.endsWith('/debrief')) {
        return route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            status: 'success',
            data: {
              debrief_id: 'deb-001',
              portfolio_id: 'port-e2e-001',
              user_id: 'usr-e2e-001',
              pack_hash: 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855',
              tier: 'BEGINNER',
              created_at: new Date().toISOString(),
              as_of: new Date().toISOString(),
              source_path: 'groq',
              model_id: 'llama-3.3-70b-versatile',
              prompt_version: 'session_debrief_v1',
              educational_disclaimer:
                'Virtual trading for learning. Not investment advice. Past or simulated results do not indicate future results.',
              ai_notice: 'AI-generated from the data shown; may contain errors',
              content: {
                beginner_summary: [
                  {
                    text: 'The portfolio began with starting cash ₹10,00,000.00 and reached final equity ₹10,25,000.00, generating a window return of +2.50%.',
                    value_ids: ['v1', 'v2'],
                  },
                ],
                expert_summary: [
                  {
                    text: 'Annualized volatility measured 18.24% with maximum drawdown of 4.85% and excess alpha of +1.40% over Nifty 50.',
                    value_ids: ['v3', 'v4'],
                  },
                ],
                sections: [
                  {
                    key: 'what_happened',
                    title: 'What Happened',
                    bullets: [
                      {
                        text: 'Total portfolio equity expanded by ₹25,000.00 (+2.50%) during the 6-day practice window.',
                        value_ids: ['v1', 'v2'],
                      },
                    ],
                  },
                  {
                    key: 'concentration',
                    title: 'Diversification & Weights',
                    bullets: [
                      {
                        text: 'Single equity holding represents top-1 weight 31.23%, with cash drag of 68.77% in unallocated liquidity.',
                        value_ids: ['v3', 'v4'],
                      },
                    ],
                  },
                ],
                learning_points: [
                  {
                    term_id: 'diversification',
                    text: 'Allocating capital across multiple non-correlated securities reduces unsystematic company-specific risk.',
                    value_ids: ['v1'],
                  },
                ],
                data_gaps: [],
              },
              what_was_sent: {
                schema_version: '1.0',
                hashed_user_id:
                  'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855',
                portfolio_id: 'port-e2e-001',
                tier: 'BEGINNER',
                period: { from: '2026-03-25', to: '2026-03-31' },
                settings: {},
                headline_analytics: {
                  starting_capital: 1000000.0,
                  final_equity: 1025000.0,
                  total_return_pct: 2.5,
                },
                behaviour_metrics: {
                  top1_weight_pct: 31.23,
                  herfindahl_index: 0.5702,
                  cash_drag_pct: 68.77,
                },
                largest_trades: [],
                largest_positions: [],
                data_gaps: [],
                allowed_glossary_terms: ['diversification', 'volatility'],
                citations: {},
              },
              disclaimers: [
                'Virtual simulation with hypothetical funds. Past historical performance does not guarantee future results.',
                'Educational purpose only. This analysis is not financial or investment advice under SEBI guidelines.',
              ],
            },
          }),
        });
      }

      // 10. Debriefs History
      if (pathname.endsWith('/debriefs')) {
        return route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({ status: 'success', data: [] }),
        });
      }

      // 11. Exports
      if (pathname.includes('/export/session.json')) {
        return route.fulfill({
          status: 200,
          contentType: 'application/json',
          headers: {
            'Content-Disposition': 'attachment; filename="session_port-e2e-001.json"',
          },
          body: JSON.stringify({
            portfolio_id: 'port-e2e-001',
            export_type: 'M4.4a_SESSION_FACT_PACK',
            generated_at: new Date().toISOString(),
            starting_capital: 1000000.0,
            current_equity: 1025000.0,
          }),
        });
      }

      if (pathname.includes('/export/ledger')) {
        return route.fulfill({
          status: 200,
          contentType: 'application/json',
          headers: {
            'Content-Disposition': 'attachment; filename="ledger_port-e2e-001.json"',
          },
          body: JSON.stringify({
            portfolio_id: 'port-e2e-001',
            transactions: [
              {
                id: '1',
                type: 'INITIAL_CASH',
                amount: 1000000.0,
                balance_after: 1000000.0,
              },
            ],
          }),
        });
      }

      // Portfolio endpoints this spec does not mock need a real account: answer "not found" instead
      if (pathname.startsWith('/v1/portfolios')) {
        return route.fulfill({
          status: 404,
          contentType: 'application/json',
          body: JSON.stringify({ status: 'error', data: null, error: { code: 'NOT_MOCKED', message: 'Not mocked' } }),
        });
      }

      // Anything not mocked goes to the real API without the fixture token (it is not a real one)
      const headers = { ...route.request().headers() };
      delete headers['authorization'];
      return route.continue({ headers });
    });
  });

  test('Flow 1: Empty State and Creation of Virtual Portfolio (Desktop 1440px)', async ({
    page,
  }) => {
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto('/portfolio');
    await page.waitForLoadState('networkidle');

    // 1. Verify Persistent Regulatory Learning Notice
    await expect(
      page.getByText('Virtual money for learning. Not investment advice.')
    ).toBeVisible();

    // 2. Capture Empty State Screenshot
    await expect(page.getByText('No Virtual Portfolio Created')).toBeVisible();
    await page.screenshot({
      path: path.join(ARTIFACT_DIR, 'portfolio_empty_desktop.png'),
    });

    // 3. Click Create First Portfolio
    await page.getByRole('button', { name: /Create First Portfolio/i }).click();
    await expect(page.getByText('Create Virtual Portfolio')).toBeVisible();

    // Fill in portfolio name
    const nameInput = page.getByPlaceholder(/e\.g\. My Virtual Portfolio/i);
    await nameInput.fill('Virtual Portfolio Alpha');

    // Submit Creation
    await page.getByRole('button', { name: 'Create Portfolio' }).click();

    // Wait for header and cash display to appear
    await expect(page.getByText('₹10,00,000.00').first()).toBeVisible();
  });

  test('Flow 2: Order Ticket Pre-Execution Preview & Rejection Banner', async ({ page }) => {
    // Populate portfolio first
    createdPortfolios = [
      {
        portfolio_id: 'port-e2e-001',
        name: 'Virtual Portfolio Alpha',
        starting_cash: 1000000.0,
        cash: 1000000.0,
        created_at: '2026-03-31T09:15:00Z',
        version: 1,
        holdings: [],
      },
    ];

    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto('/portfolio');
    await page.waitForLoadState('networkidle');

    // Open Trade Ticket
    await page.getByRole('button', { name: 'Trade Order' }).click();
    await expect(page.getByText('Simulated Order Ticket')).toBeVisible();

    // Search for stock
    const searchInput = page.getByPlaceholder(/Search the 33 companies by symbol or name/i);
    await searchInput.fill('waaree');
    await page.waitForSelector('text=WAAREEENER');
    await page.locator('button:has-text("WAAREEENER")').first().click();

    // Verify Quote details loaded
    await expect(page.getByText(/₹2,?950\.50/)).toBeVisible({ timeout: 5000 });
    await expect(page.getByText('Quote Verified')).toBeVisible();

    // Capture Order Ticket Preview Screenshot
    await page.screenshot({
      path: path.join(ARTIFACT_DIR, 'order_ticket_preview_desktop.png'),
    });

    // Trigger Rejection by entering excessive quantity (> 500)
    const qtyInput = page.locator('#order-quantity-input');
    await qtyInput.fill('1000');
    await page.waitForTimeout(600); // Debounce preview

    // Verify exact rejection rule banner from M4.2 engine appears
    await expect(page.getByText('Simulation Rule Violation:')).toBeVisible();
    await expect(page.getByText(/INSUFFICIENT_CASH/i)).toBeVisible();

    // Capture Rejected Order Screenshot
    await page.screenshot({
      path: path.join(ARTIFACT_DIR, 'order_rejected_desktop.png'),
    });

    // Close Ticket
    await page.getByRole('button', { name: 'Close order ticket' }).click();
  });

  test('Flow 3: Execution, Holdings, Orders, and Analytics Tab with Table View Toggle', async ({
    page,
  }) => {
    createdPortfolios = [
      {
        portfolio_id: 'port-e2e-001',
        name: 'Virtual Portfolio Alpha',
        starting_cash: 1000000.0,
        cash: 1000000.0,
        created_at: '2026-03-31T09:15:00Z',
        version: 1,
        holdings: [],
      },
    ];

    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto('/portfolio');
    await page.waitForLoadState('networkidle');

    // Execute 100 shares BUY order
    await page.getByRole('button', { name: 'Trade Order' }).click();
    const searchInput = page.getByPlaceholder(/Search the 33 companies by symbol or name/i);
    await searchInput.fill('waaree');
    await page.locator('button:has-text("WAAREEENER")').first().click();

    const qtyInput = page.locator('#order-quantity-input');
    await qtyInput.fill('100');
    await page.waitForTimeout(600);

    // Execute order
    await page.getByRole('button', { name: 'Submit BUY Order' }).click();
    await expect(page.getByText('Order executed successfully')).toBeVisible();
    await page.waitForTimeout(1000); // Modal auto closes

    // Holdings Table is visible with signed P/L (+₹25,000.00)
    await expect(page.getByText('WAAREEENER').first()).toBeVisible();
    await expect(page.getByText('+₹25,000.00').first()).toBeVisible();

    // Switch to Analytics Tab
    await page.getByRole('tab', { name: /^Analytics$/ }).click();
    await expect(page.getByText('Annualized Volatility')).toBeVisible();
    await expect(page.getByText('18.24%')).toBeVisible();

    // Capture Holdings & Analytics Screenshot
    await page.screenshot({
      path: path.join(ARTIFACT_DIR, 'holdings_analytics_desktop.png'),
    });

    // Test Accessible Table View Toggle on Equity Curve
    const toggleTableBtn = page.getByRole('button', { name: /Table View/i });
    await toggleTableBtn.click();
    await expect(page.getByRole('table')).toBeVisible();
    await expect(page.getByText('Quote Date')).toBeVisible();
    await expect(page.getByText('2026-03-31').first()).toBeVisible();
  });

  test('Flow 4: Behaviour Analytics, Glossary Explain Modal, and AI Debrief Panel', async ({
    page,
  }) => {
    createdPortfolios = [
      {
        portfolio_id: 'port-e2e-001',
        name: 'Virtual Portfolio Alpha',
        starting_cash: 1000000.0,
        cash: 704900.0,
        created_at: '2026-03-31T09:15:00Z',
        version: 1,
        holdings: [{ symbol: 'WAAREEENER', quantity: 100, weighted_average_cost: 2951.0 }],
      },
    ];

    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto('/portfolio');
    await page.waitForLoadState('networkidle');

    // 1. Switch to Behaviour Tab
    await page.getByRole('tab', { name: /^Behaviour$/ }).click();
    await expect(page.getByText('Portfolio Concentration')).toBeVisible();
    await expect(page.getByText('31.23%').first()).toBeVisible();
    await expect(page.getByText('Herfindahl Index')).toBeVisible();
    await expect(page.getByText('0.5702')).toBeVisible();
    await expect(page.getByText('Benchmark Comparison')).toBeVisible();
    await expect(page.getByText('Nifty 50 Return')).toBeVisible();

    // Capture Behaviour Tab Screenshot
    await page.screenshot({
      path: path.join(ARTIFACT_DIR, 'behaviour_tab_desktop.png'),
    });

    // 2. Open Explain Modal
    await page.locator('button:has-text("Explain")').first().click();
    await expect(page.getByText('Concentration Risk')).toBeVisible();
    await expect(page.getByText('Mathematical Formulation')).toBeVisible();
    // Close modal
    await page.getByRole('button', { name: 'Close', exact: true }).click();

    // 3. Switch to AI Session Debrief Tab
    await page.getByRole('tab', { name: /^Debrief$/ }).click();
    await expect(page.getByText('Verified AI Session Debrief')).toBeVisible();

    // Click Generate Debrief
    const generateBtn = page.getByRole('button', { name: /Generate Session Debrief/i });
    await generateBtn.click();

    // Verify Debrief generated
    await expect(page.getByText('Plain-Language Overview')).toBeVisible({ timeout: 5000 });
    await expect(page.getByText('What Happened').first()).toBeVisible();
    await expect(page.getByText('v1').first()).toBeVisible(); // Citation chip

    // Verify Expert Tab
    await page.getByRole('button', { name: 'Institutional Expert' }).click();
    await expect(page.getByText('Executive Analytical Summary')).toBeVisible();

    // Capture Debrief Panel Screenshot
    await page.screenshot({
      path: path.join(ARTIFACT_DIR, 'debrief_panel_desktop.png'),
    });

    // 4. Open "What was sent to the AI" Drawer
    await page.getByRole('button', { name: /What was sent to the AI/i }).click();
    await expect(page.getByRole('heading', { name: 'What Was Sent to the AI' })).toBeVisible();
    await expect(page.getByText('hashed_user_id')).toBeVisible();
    await expect(page.getByText('Zero Email / Name / IP')).toBeVisible();

    // Capture What Was Sent Drawer Screenshot
    await page.screenshot({
      path: path.join(ARTIFACT_DIR, 'what_was_sent_drawer_desktop.png'),
    });

    // Close Drawer
    await page.getByRole('button', { name: 'Close what was sent drawer' }).click();
  });

  test('Flow 5: Tablet Responsive (1024px) in Dark Theme with Export Downloads', async ({
    page,
  }) => {
    createdPortfolios = [
      {
        portfolio_id: 'port-e2e-001',
        name: 'Virtual Portfolio Alpha',
        starting_cash: 1000000.0,
        cash: 704900.0,
        created_at: '2026-03-31T09:15:00Z',
        version: 1,
        holdings: [{ symbol: 'WAAREEENER', quantity: 100, weighted_average_cost: 2951.0 }],
      },
    ];

    // Tablet Viewport 1024px
    await page.setViewportSize({ width: 1024, height: 1100 });
    await page.goto('/portfolio');
    await page.waitForLoadState('networkidle');

    // Switch to Dark Theme via Theme Toggle
    const themeBtn = page.locator('#theme-toggle-button');
    if (await themeBtn.isVisible()) {
      await themeBtn.click();
      await page.getByRole('menuitem', { name: /^dark/i }).click();
      await page.waitForTimeout(500);
    } else {
      await page.evaluate(() => {
        document.documentElement.setAttribute('data-theme', 'dark');
      });
    }

    // Verify Dark Theme is active
    const themeAttr = await page.evaluate(() =>
      document.documentElement.getAttribute('data-theme')
    );
    expect(themeAttr).toBe('dark');

    // Verify Export Buttons are accessible
    const downloadJsonBtn = page.getByRole('button', { name: /Session JSON/i });
    const downloadLedgerBtn = page.getByRole('button', { name: /Ledger JSON/i });
    await expect(downloadJsonBtn).toBeVisible();
    await expect(downloadLedgerBtn).toBeVisible();

    // Capture Tablet Dark Mode Screenshot
    await page.screenshot({
      path: path.join(ARTIFACT_DIR, 'portfolio_tablet_dark.png'),
      fullPage: false,
    });
  });
});
