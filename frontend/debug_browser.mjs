import { chromium } from 'playwright';

(async () => {
  const browser = await chromium.launch({
    executablePath: 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe',
    headless: true,
  });

  const page = await browser.newPage();
  
  page.on('console', msg => console.log(`CONSOLE [${msg.type()}]:`, msg.text()));
  page.on('pageerror', err => console.log('PAGEERROR:', err.message, err.stack));
  page.on('requestfailed', req => console.log('REQ FAILED:', req.url(), req.failure()?.errorText));

  console.log('--- Testing http://localhost:5173/markets ---');
  await page.goto('http://localhost:5173/markets', { waitUntil: 'load', timeout: 10000 }).catch(e => console.log('GOTO ERR:', e.message));
  await page.waitForTimeout(3000);
  console.log('Title:', await page.title());
  console.log('Root HTML length:', await page.evaluate(() => document.getElementById('root')?.innerHTML.length));
  console.log('First 200 chars:', await page.evaluate(() => document.getElementById('root')?.innerHTML.substring(0, 200)));

  console.log('--- Testing http://localhost:5173/compare?ids=WAAREEENER%2CPREMIERENE ---');
  await page.goto('http://localhost:5173/compare?ids=WAAREEENER%2CPREMIERENE', { waitUntil: 'load', timeout: 10000 }).catch(e => console.log('GOTO ERR:', e.message));
  await page.waitForTimeout(3000);
  console.log('Compare Root HTML length:', await page.evaluate(() => document.getElementById('root')?.innerHTML.length));
  console.log('First 200 chars:', await page.evaluate(() => document.getElementById('root')?.innerHTML.substring(0, 200)));

  await browser.close();
})();

