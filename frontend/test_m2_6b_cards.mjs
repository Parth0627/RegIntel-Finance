import { chromium } from 'playwright';

const ARTIFACT_DIR = 'C:/Users/artha/.gemini/antigravity/brain/6abc9f49-0237-4c91-9cb7-1883270b3edb';

async function runTest() {
  console.log('Starting M2.6b automated verification flow...');
  const browser = await chromium.launch({
    executablePath: 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe',
    headless: true,
  });

  const desktop = await browser.newContext({
    viewport: { width: 1280, height: 800 },
  });
  const page = await desktop.newPage();

  const results = {
    atAGlanceVisible: false,
    allCardsRendered: false,
    lenderHandlingCorrect: false,
    tableViewToggleWorks: false,
    seeEveryNumberCollapsibleWorks: false,
    tierTogglePreserved: false,
    noDerivedGapsInReadingLines: true,
  };

  try {
    // 1. Load 4 banks comparison
    console.log('1. Navigating to 4 banks comparison...');
    await page.goto('http://127.0.0.1:5173/compare?ids=HDFCBANK%2CICICIBANK%2CSBIN%2CKOTAKBANK', {
      waitUntil: 'networkidle',
      timeout: 25000,
    });
    await page.waitForTimeout(2500);

    // Verify "At a glance" section
    const atAGlance = page.locator('[data-testid="at-a-glance-section"]');
    results.atAGlanceVisible = (await atAGlance.count()) > 0;
    console.log('   At a glance section visible:', results.atAGlanceVisible);

    // Verify all 8 cards rendered
    const cardIds = [
      'card-how-big',
      'card-price-move',
      'card-pe-ratio',
      'card-net-margin',
      'card-debt',
      'card-ownership',
      'card-volatility',
      'card-dividends',
    ];

    let countFound = 0;
    for (const cid of cardIds) {
      const c = page.locator(`[data-testid="${cid}"]`);
      if ((await c.count()) > 0) countFound++;
    }
    results.allCardsRendered = countFound === 8;
    console.log(`   Cards rendered: ${countFound}/8`);

    // Verify lender handling in debt card
    const debtCard = page.locator('[data-testid="card-debt"]');
    const debtText = await debtCard.innerText();
    results.lenderHandlingCorrect = debtText.includes('Not applicable for banking & lending institutions');
    console.log('   Lender debt card replaced with explainer:', results.lenderHandlingCorrect);

    // Verify Table-View Toggle on market cap card
    const toggleBtn = page.locator('[data-testid="card-how-big"] button[title="Toggle Table View"]');
    await toggleBtn.click();
    await page.waitForTimeout(500);
    const tableEl = page.locator('[data-testid="card-how-big"] table');
    results.tableViewToggleWorks = (await tableEl.count()) > 0;
    console.log('   Table view toggle displays accessible table:', results.tableViewToggleWorks);
    // Toggle back
    await toggleBtn.click();

    // Verify "See every number" collapsible
    const seeEveryNumberPanel = page.locator('[data-testid="see-every-number-panel"]');
    const seeBtn = seeEveryNumberPanel.locator('button');
    console.log('   Clicking "See every number" to expand full scorecard table...');
    await seeBtn.click();
    await page.waitForTimeout(1000);
    const expandedTable = seeEveryNumberPanel.locator('table');
    results.seeEveryNumberCollapsibleWorks = (await expandedTable.count()) > 0;
    console.log('   Full table successfully expanded inside collapsible panel:', results.seeEveryNumberCollapsibleWorks);

    // Check reading lines for derived gap words (no "gap of", "difference of", "percentage points")
    const cardTexts = await atAGlance.innerText();
    if (
      cardTexts.includes('gap of') ||
      cardTexts.includes('difference of') ||
      cardTexts.includes('percentage points')
    ) {
      results.noDerivedGapsInReadingLines = false;
    }
    console.log('   Reading lines contain zero derived gaps/differences:', results.noDerivedGapsInReadingLines);

    // Verify switching to Expert view
    const expertBtn = page.locator('button:has-text("Expert View")');
    await expertBtn.click();
    await page.waitForTimeout(1000);
    // In expert view, seeEveryNumberPanel is NOT rendered; table is rendered directly as main content
    const seePanelInExpert = page.locator('[data-testid="see-every-number-panel"]');
    results.tierTogglePreserved = (await seePanelInExpert.count()) === 0;
    console.log('   Expert view displays table directly without see-every-number panel:', results.tierTogglePreserved);

    // Switch back to Beginner view for screenshots
    const beginnerBtn = page.locator('button:has-text("Beginner View")');
    await beginnerBtn.click();
    await page.waitForTimeout(1000);

    // Capture Desktop Light Screenshot
    await page.screenshot({ path: `${ARTIFACT_DIR}/m2_6b_at_a_glance_desktop_light.png` });

    // Switch to dark theme
    await page.evaluate(() => {
      document.documentElement.setAttribute('data-theme', 'dark');
      localStorage.setItem('regintel_theme', 'dark');
    });
    await page.waitForTimeout(500);
    await page.screenshot({ path: `${ARTIFACT_DIR}/m2_6b_at_a_glance_desktop_dark.png` });

    // Capture Tablet context
    const tablet = await browser.newContext({
      viewport: { width: 768, height: 1024 },
    });
    const tPage = await tablet.newPage();
    await tPage.goto('http://127.0.0.1:5173/compare?ids=HDFCBANK%2CICICIBANK%2CSBIN%2CKOTAKBANK', {
      waitUntil: 'networkidle',
      timeout: 20000,
    });
    await tPage.waitForTimeout(2000);
    await tPage.screenshot({ path: `${ARTIFACT_DIR}/m2_6b_at_a_glance_tablet_light.png` });

    // Tablet dark
    await tPage.evaluate(() => {
      document.documentElement.setAttribute('data-theme', 'dark');
    });
    await tPage.waitForTimeout(500);
    await tPage.screenshot({ path: `${ARTIFACT_DIR}/m2_6b_at_a_glance_tablet_dark.png` });

    console.log('\n--- VERIFICATION SUMMARY ---');
    console.log(JSON.stringify(results, null, 2));

    const allPassed = Object.values(results).every(Boolean);
    if (!allPassed) {
      console.error('Some tests failed!');
      process.exit(1);
    }
    console.log('ALL M2.6b VERIFICATION CHECKS PASSED!');
  } catch (err) {
    console.error('Test execution error:', err);
    process.exit(1);
  } finally {
    await browser.close();
  }
}

runTest();
