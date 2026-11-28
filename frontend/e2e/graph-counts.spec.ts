import { test, expect, Page } from '@playwright/test';

/**
 * Fix 1: the graph counter must match exactly what Cytoscape draws in the current view.
 * Fixture pages (/intelligence?fixture=...) need no backend and expose window.__cy.
 */

async function openFixture(page: Page, fixture: string) {
  await page.goto(`/intelligence?fixture=${fixture}`);
  await page.waitForSelector('canvas', { timeout: 10000 });
  await page.waitForFunction(() => Boolean((window as any).__cy));
}

/** Counts real (non "+N more") nodes and edges currently mounted in Cytoscape. */
async function drawnCounts(page: Page): Promise<{ nodes: number; edges: number; expanders: number }> {
  return page.evaluate(() => {
    const cy = (window as any).__cy;
    const isExp = (n: any) => Boolean(n.data('isExpander'));
    return {
      nodes: cy.nodes().filter((n: any) => !isExp(n)).length,
      edges: cy.edges().filter((e: any) => !isExp(e.source()) && !isExp(e.target())).length,
      expanders: cy.nodes().filter((n: any) => isExp(n)).length,
    };
  });
}

async function switchView(page: Page, view: 'Standard View' | 'Expert View') {
  // Mark the current instance (kept in the page), then wait for Cytoscape to be rebuilt
  await page.evaluate(() => {
    (window as any).__cy.__stale = true;
  });
  await page.getByRole('button', { name: view }).click();
  await page.waitForFunction(() => (window as any).__cy && !(window as any).__cy.__stale);
}

test.describe('Graph counter follows the visible view', () => {
  test('Aadhar-like network: Standard 5/4, Expert 11/10, label equals drawn elements', async ({ page }) => {
    await openFixture(page, 'aadhar_like');
    const label = page.getByTestId('graph-count');

    // Standard (default)
    await expect(label).toHaveText('(5 nodes, 4 edges)');
    expect(await drawnCounts(page)).toEqual({ nodes: 5, edges: 4, expanders: 0 });

    // Expert
    await switchView(page, 'Expert View');
    await expect(label).toHaveText('(11 nodes, 10 edges)');
    expect(await drawnCounts(page)).toEqual({ nodes: 11, edges: 10, expanders: 0 });

    // Back to Standard: the counter follows
    await switchView(page, 'Standard View');
    await expect(label).toHaveText('(5 nodes, 4 edges)');

    // Full-network total is kept in the tooltip
    await expect(label).toHaveAttribute('title', '11 nodes, 10 edges in the full network');
  });

  test('"+N more" collapsing shows "Showing X of Y" with the full total in the tooltip', async ({ page }) => {
    await openFixture(page, '40_nodes');
    const label = page.getByTestId('graph-count');
    const drawn = await drawnCounts(page);
    expect(drawn.expanders).toBeGreaterThan(0);

    // Standard: root + 1 promoter + 25 subsidiaries in view; 8 subsidiaries shown before "+17 more"
    await expect(label).toHaveText(
      `Showing ${drawn.nodes} of 27 nodes, ${drawn.edges} of 26 edges`
    );
    expect(drawn).toEqual({ nodes: 10, edges: 9, expanders: 1 });
    await expect(label).toHaveAttribute('title', '40 nodes, 39 edges in the full network');
  });

  test('view tooltips explain Standard and Expert', async ({ page }) => {
    await openFixture(page, 'aadhar_like');
    await expect(page.getByRole('button', { name: 'Standard View' })).toHaveAttribute(
      'title',
      'Owners, promoters and subsidiaries'
    );
    await expect(page.getByRole('button', { name: 'Expert View' })).toHaveAttribute(
      'title',
      'Adds investors, lenders and the statutory auditor'
    );
  });

  test('the 1 Hop / 2 Hops control no longer exists', async ({ page }) => {
    await openFixture(page, 'aadhar_like');
    await expect(page.getByText('Graph Depth')).toHaveCount(0);
    await expect(page.getByRole('button', { name: /^1 Hop$/ })).toHaveCount(0);
    await expect(page.getByRole('button', { name: /^2 Hops$/ })).toHaveCount(0);
    await expect(
      page.getByText('Click a company or person to explore its connections', { exact: false })
    ).toBeVisible();
  });
});
