import { chromium } from 'playwright';

const ARTIFACT_DIR = 'C:/Users/artha/.gemini/antigravity/brain/6abc9f49-0237-4c91-9cb7-1883270b3edb';

async function capture() {
  const browser = await chromium.launch({
    executablePath: 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe',
    headless: true,
  });

  // Desktop context
  const desktop = await browser.newContext({
    viewport: { width: 1280, height: 800 },
  });
  const dPage = await desktop.newPage();

  // Tablet context
  const tablet = await browser.newContext({
    viewport: { width: 768, height: 1024 },
  });
  const tPage = await tablet.newPage();

  try {
    // 1. Banking comparison - Desktop Light
    console.log('Capturing Banking comparison desktop...');
    await dPage.goto('http://127.0.0.1:5173/compare?ids=HDFCBANK%2CICICIBANK', { waitUntil: 'networkidle', timeout: 20000 });
    await dPage.waitForTimeout(2500);
    await dPage.screenshot({ path: `${ARTIFACT_DIR}/m2_4e_banks_desktop_simple.png` });

    // Toggle to Detailed view
    const detailedBtn = dPage.locator('button:has-text("Detailed")');
    if (await detailedBtn.count() > 0) {
      await detailedBtn.click();
      await dPage.waitForTimeout(1000);
      await dPage.screenshot({ path: `${ARTIFACT_DIR}/m2_4e_banks_desktop_detailed.png` });
    }

    // 2. Banking comparison - Tablet
    console.log('Capturing Banking comparison tablet...');
    await tPage.goto('http://127.0.0.1:5173/compare?ids=HDFCBANK%2CICICIBANK', { waitUntil: 'networkidle', timeout: 20000 });
    await tPage.waitForTimeout(2500);
    await tPage.screenshot({ path: `${ARTIFACT_DIR}/m2_4e_banks_tablet_simple.png` });

    // 3. Same-sector comparison
    console.log('Capturing Solar sector comparison...');
    await dPage.goto('http://127.0.0.1:5173/compare?ids=WAAREEENER%2CPREMIERENE', { waitUntil: 'networkidle', timeout: 20000 });
    await dPage.waitForTimeout(2500);
    await dPage.screenshot({ path: `${ARTIFACT_DIR}/m2_4e_solar_desktop_simple.png` });

    // 4. Portfolio page verification
    console.log('Capturing Portfolio page...');
    await dPage.goto('http://127.0.0.1:5173/portfolio', { waitUntil: 'networkidle', timeout: 20000 });
    await dPage.waitForTimeout(2000);
    await dPage.screenshot({ path: `${ARTIFACT_DIR}/m4_portfolio_fixed_desktop.png` });

    console.log('All M2.4e and M4 verification screenshots captured successfully!');
  } catch (err) {
    console.error('Error during capture:', err);
  } finally {
    await browser.close();
  }
}

capture();
