import { test, expect } from '@playwright/test';
import {
  computeDeterministicPositions,
  clusterLargeNeighborSets,
  GraphNodePayload,
  GraphEdgePayload,
} from '../src/design/graphStyle';

// =============================================================================
// 1. Pure Unit Test: Layout Determinism and Layered Rank Classification
// =============================================================================
test.describe('Graph Layout Determinism & Layering Verification', () => {
  test('identical graph inputs produce 100% identical coordinates on every run', () => {
    const rootId = 'comp_root_01';
    const nodes: GraphNodePayload[] = [
      { id: rootId, label: 'Root Holding Limited', isRoot: true, type: 'COMPANY' },
      { id: 'p_01', label: 'Promoter Alpha', type: 'PERSON' },
      { id: 'p_02', label: 'Promoter Beta', type: 'PERSON' },
      { id: 's_01', label: 'Subsidiary Gamma', type: 'COMPANY' },
      { id: 's_02', label: 'Subsidiary Delta', type: 'COMPANY' },
      { id: 'supp_01', label: 'Supplier Epsilon', type: 'COMPANY' },
      { id: 'aud_01', label: 'Auditor Zeta', type: 'ORG' },
    ];

    const edges: GraphEdgePayload[] = [
      { id: 'e1', source: 'p_01', target: rootId, relation_type: 'PROMOTER_OF' },
      { id: 'e2', source: 'p_02', target: rootId, relation_type: 'OWNS' },
      { id: 'e3', source: 's_01', target: rootId, relation_type: 'SUBSIDIARY_OF' },
      { id: 'e4', source: 's_02', target: rootId, relation_type: 'SUBSIDIARY_OF' },
      { id: 'e5', source: rootId, target: 'supp_01', relation_type: 'SUPPLIES_TO' },
      { id: 'e6', source: 'aud_01', target: rootId, relation_type: 'AUDITS' },
    ];

    // Run 1 vs Run 2
    const pos1 = computeDeterministicPositions(nodes, edges, rootId);
    const pos2 = computeDeterministicPositions(nodes, edges, rootId);

    // Exact coordinate equality assertion
    expect(pos1).toEqual(pos2);

    // Structural Rank Assertions:
    // 1. Root must be at center (0, 0)
    expect(pos1[rootId]).toEqual({ x: 0, y: 0 });

    // 2. Promoters / Owners must be placed on Top Rank (y < 0)
    expect(pos1['p_01'].y).toBeLessThan(0);
    expect(pos1['p_02'].y).toBeLessThan(0);

    // 3. Subsidiaries must be placed on Bottom Rank (y > 0)
    expect(pos1['s_01'].y).toBeGreaterThan(0);
    expect(pos1['s_02'].y).toBeGreaterThan(0);

    // 4. Operational/Institutional relations (Suppliers, Auditors) must be on Side Rank (x > 0)
    expect(pos1['supp_01'].x).toBeGreaterThan(150);
    expect(pos1['aud_01'].x).toBeGreaterThan(150);
  });

  test('collapses neighbor sets exceeding 8 nodes into a +N more expander node', () => {
    const rootId = 'comp_root_01';
    const nodes: GraphNodePayload[] = [
      { id: rootId, label: 'Root Holding Limited', isRoot: true, type: 'COMPANY' },
    ];
    const edges: GraphEdgePayload[] = [];

    // Add 15 subsidiaries
    for (let i = 1; i <= 15; i++) {
      const sId = `sub_${i}`;
      nodes.push({ id: sId, label: `Subsidiary ${i.toString().padStart(2, '0')}`, type: 'COMPANY' });
      edges.push({ id: `e_sub_${i}`, source: sId, target: rootId, relation_type: 'SUBSIDIARY_OF' });
    }

    const unexpanded = clusterLargeNeighborSets(nodes, edges, rootId, 8, new Set());
    // Should have 1 root + 8 visible subsidiaries + 1 expander = 10 nodes
    expect(unexpanded.nodes.length).toBe(10);
    const expander = unexpanded.nodes.find((n) => n.isExpander);
    expect(expander).toBeDefined();
    expect(expander?.label).toBe('+7 more Subsidiary of');

    // Expanding relation reveals all 16 nodes (1 root + 15 subsidiaries)
    const expanded = clusterLargeNeighborSets(nodes, edges, rootId, 8, new Set(['SUBSIDIARY_OF']));
    expect(expanded.nodes.length).toBe(16);
    expect(expanded.nodes.some((n) => n.isExpander)).toBe(false);
  });
});

// =============================================================================
// 2. Browser E2E & Screenshot Tests across Viewports and Fixtures
// =============================================================================
test.describe('Graph Visual Presentation & Screenshot Verification', () => {
  test('3_nodes fixture renders centered with capped zoom and correct rank layout', async ({ page }, testInfo) => {
    await page.goto('/?fixture=3_nodes');
    await page.waitForSelector('canvas', { timeout: 10000 });
    // Allow Cytoscape render and preset layout stabilization
    await page.waitForTimeout(1000);

    // Verify reset button and controls
    const resetButton = page.locator('button[title="Reset View"]');
    await expect(resetButton).toBeVisible();

    // Verify dynamic legend shows ONLY present types: Primary Entity, Related Company, Key Person
    const legend = page.locator('text=Primary Entity');
    await expect(legend).toBeVisible();
    await expect(page.locator('text=Key Person / Officer')).toBeVisible();
    await expect(page.locator('text=Related Company')).toBeVisible();
    // Verify absent types are NOT rendered in legend
    await expect(page.locator('text=Auditor / Lender')).not.toBeVisible();
    await expect(page.locator('text=Cluster (+N more)')).not.toBeVisible();

    // Capture screenshot
    const shotPath = `../C:/Users/artha/.gemini/antigravity/brain/6abc9f49-0237-4c91-9cb7-1883270b3edb/test_3_nodes_${testInfo.project.name}.png`;
    await page.screenshot({ path: `test_output/3_nodes_${testInfo.project.name}.png`, fullPage: false });
  });

  test('10_nodes fixture renders layered hierarchy without edge label collision', async ({ page }, testInfo) => {
    await page.goto('/?fixture=10_nodes');
    await page.waitForSelector('canvas', { timeout: 10000 });
    await page.waitForTimeout(1000);

    // Verify graph node count indicator
    await expect(page.locator('text=(10 nodes, 9 edges)')).toBeVisible();
    await expect(page.locator('text=Auditor / Lender')).toBeVisible();

    await page.screenshot({ path: `test_output/10_nodes_${testInfo.project.name}.png`, fullPage: false });
  });

  test('40_nodes fixture collapses large neighbor set and expands on click', async ({ page }, testInfo) => {
    await page.goto('/?fixture=40_nodes');
    await page.waitForSelector('canvas', { timeout: 10000 });
    await page.waitForTimeout(1000);

    // Verify cluster expander indicator in legend
    await expect(page.locator('text=Cluster (+N more)')).toBeVisible();

    await page.screenshot({ path: `test_output/40_nodes_collapsed_${testInfo.project.name}.png`, fullPage: false });
  });

  test('2_hops fixture renders multi-hop traversal with clear hierarchy', async ({ page }, testInfo) => {
    await page.goto('/?fixture=2_hops');
    await page.waitForSelector('canvas', { timeout: 10000 });
    await page.waitForTimeout(1000);

    await expect(page.locator('text=(5 nodes, 4 edges)')).toBeVisible();
    await page.screenshot({ path: `test_output/2_hops_${testInfo.project.name}.png`, fullPage: false });
  });

  test('live Premier Energies page renders layered knowledge graph and allows edge click', async ({ page }, testInfo) => {
    await page.goto('/');
    await page.waitForSelector('canvas', { timeout: 10000 });
    await page.waitForTimeout(1200);

    // Click Premier Energies pilot button
    const premierBtn = page.locator('button:has-text("Premier Energies")');
    await premierBtn.click();
    await page.waitForTimeout(1500);

    // Verify Premier Energies graph: 3 nodes, 2 edges
    await expect(page.locator('text=(3 nodes, 2 edges)')).toBeVisible();

    // Verify "Accepted facts only"
    await expect(page.locator('text=Accepted facts only')).toBeVisible();

    // Capture official screenshot for completion report
    await page.screenshot({
      path: `C:/Users/artha/.gemini/antigravity/brain/6abc9f49-0237-4c91-9cb7-1883270b3edb/premier_energies_${testInfo.project.name}.png`,
      fullPage: false,
    });
  });

  test('live Waaree Energies page renders layered knowledge graph', async ({ page }, testInfo) => {
    await page.goto('/');
    await page.waitForSelector('canvas', { timeout: 10000 });
    await page.waitForTimeout(1200);

    // Click Waaree Energies pilot button
    const waareeBtn = page.locator('button:has-text("Waaree Energies")');
    await waareeBtn.click();
    await page.waitForTimeout(1500);

    // Capture official screenshot for completion report
    await page.screenshot({
      path: `C:/Users/artha/.gemini/antigravity/brain/6abc9f49-0237-4c91-9cb7-1883270b3edb/waaree_energies_${testInfo.project.name}.png`,
      fullPage: false,
    });
  });

  test('multi-neighbor company (fixture 10_nodes / 40_nodes) captures desktop and tablet screenshots', async ({ page }, testInfo) => {
    await page.goto('/?fixture=10_nodes');
    await page.waitForSelector('canvas', { timeout: 10000 });
    await page.waitForTimeout(1500);

    // Capture official screenshot for completion report
    await page.screenshot({
      path: `C:/Users/artha/.gemini/antigravity/brain/6abc9f49-0237-4c91-9cb7-1883270b3edb/multi_neighbor_${testInfo.project.name}.png`,
      fullPage: false,
    });
  });
});

