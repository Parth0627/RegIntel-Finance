import { chromium } from 'playwright';

const ARTIFACT_DIR = 'C:/Users/artha/.gemini/antigravity/brain/6abc9f49-0237-4c91-9cb7-1883270b3edb';

(async () => {
  const browser = await chromium.launch({
    executablePath: 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe',
    headless: true,
  });

  const context = await browser.newContext({
    viewport: { width: 1440, height: 900 },
  });

  const page = await context.newPage();

  // 1. Markets Dashboard
  console.log('Capturing Markets Dashboard...');
  await page.goto('http://127.0.0.1:5173/markets', { waitUntil: 'networkidle', timeout: 15000 });
  await page.waitForTimeout(2000);
  await page.screenshot({ path: `${ARTIFACT_DIR}/markets_dashboard_desktop.png`, fullPage: false });

  // 2. Stock Compare Page
  console.log('Capturing Compare Page...');
  await page.goto('http://127.0.0.1:5173/compare?ids=WAAREEENER%2CPREMIERENE', { waitUntil: 'networkidle', timeout: 15000 });
  await page.waitForTimeout(2000);
  await page.screenshot({ path: `${ARTIFACT_DIR}/compare_page_desktop.png`, fullPage: false });

  // 3. Stock Page
  console.log('Capturing Stock Page...');
  await page.goto('http://127.0.0.1:5173/stock/WAAREEENER', { waitUntil: 'networkidle', timeout: 15000 });
  await page.waitForTimeout(2000);
  await page.screenshot({ path: `${ARTIFACT_DIR}/stock_page_desktop.png`, fullPage: false });

  console.log('All screenshots captured successfully!');
  await browser.close();
})();

