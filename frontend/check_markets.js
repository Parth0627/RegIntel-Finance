const { chromium } = require('playwright');

(async () => {
  const browser = await chromium.launch({ headless: true });
  const page = await browser.newPage();
  page.on('console', msg => console.log('BROWSER CONSOLE:', msg.type(), msg.text()));
  page.on('pageerror', err => console.log('PAGE ERROR:', err.message, '\nSTACK:\n', err.stack));
  try {
    await page.goto('http://127.0.0.1:5173/markets', { waitUntil: 'load', timeout: 10000 });
    await page.waitForTimeout(2000);
    console.log('PAGE TITLE:', await page.title());
    const bodyText = await page.innerText('body');
    console.log('BODY TEXT PREVIEW:\n', bodyText.substring(0, 300));
  } catch (e) {
    console.log('PLAYWRIGHT ERR:', e.message);
  } finally {
    await browser.close();
  }
})();
