import { chromium } from 'playwright';

const ARTIFACT_DIR = 'C:/Users/artha/.gemini/antigravity/brain/6abc9f49-0237-4c91-9cb7-1883270b3edb';

async function capture() {
  const browser = await chromium.launch({
    executablePath: 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe',
    headless: true,
  });
  const page = await browser.newPage({ viewport: { width: 1366, height: 900 } });
  
  // 1. Beginner View with Charts and Cards
  await page.goto('http://127.0.0.1:5173/compare?ids=HDFCBANK%2CICICIBANK%2CSBIN', { waitUntil: 'networkidle' });
  await page.waitForTimeout(2000);
  await page.screenshot({ path: `${ARTIFACT_DIR}/m2_6b_full_compare_page.png`, fullPage: true });

  // 2. Switch to Expert View to verify automatic switch to detailed summary
  const expertBtn = page.locator('button:has-text("Expert View")');
  await expertBtn.click();
  await page.waitForTimeout(2000);
  await page.screenshot({ path: `${ARTIFACT_DIR}/m2_6b_expert_detailed_summary.png`, fullPage: true });

  await browser.close();
  console.log('Captured full comparison screenshots successfully!');
}

capture();
