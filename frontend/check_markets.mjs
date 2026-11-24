import { chromium } from 'playwright';

(async () => {
  const browser = await chromium.launch({
    executablePath: 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe',
    headless: true,
  });
  const page = await browser.newPage();
  
  page.on('console', msg => {
    console.log(`[CONSOLE ${msg.type().toUpperCase()}]:`, msg.text());
  });
  
  page.on('pageerror', err => {
    console.log('[UNCAUGHT PAGE ERROR]:', err.message);
    console.log('[STACK]:', err.stack);
  });

  page.on('requestfailed', req => {
    console.log('[REQUEST FAILED]:', req.url(), req.failure()?.errorText);
  });

  console.log('--- Navigating to http://127.0.0.1:5173/markets ---');
  try {
    const res = await page.goto('http://127.0.0.1:5173/markets', { waitUntil: 'load', timeout: 10000 });
    console.log('HTTP Status:', res?.status());
    await page.waitForTimeout(2000);
    const title = await page.title();
    console.log('Page Title:', title);
    const html = await page.content();
    console.log('HTML Length:', html.length);
    console.log('Root innerHTML snippet:', (await page.innerHTML('#root')).substring(0, 300));
  } catch (err) {
    console.log('Navigation Error:', err.message);
  }

  console.log('\n--- Navigating to http://127.0.0.1:5173/compare?ids=WAAREEENER%2CPREMIERENE ---');
  try {
    const res2 = await page.goto('http://127.0.0.1:5173/compare?ids=WAAREEENER%2CPREMIERENE', { waitUntil: 'load', timeout: 10000 });
    console.log('HTTP Status:', res2?.status());
    await page.waitForTimeout(2000);
    console.log('Compare root innerHTML length:', (await page.innerHTML('#root')).length);
    console.log('Compare root content snippet:\n', (await page.innerText('#root')).substring(0, 300));
  } catch (err) {
    console.log('Compare Navigation Error:', err.message);
  }

  await browser.close();
})();
