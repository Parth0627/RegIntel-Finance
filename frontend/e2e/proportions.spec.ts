import { test, expect, Page } from '@playwright/test';

/**
 * Stage UI-2c: proportion checks for every main customer page, in dark and light themes,
 * at 1440 x 900 with device scale factor 1. `npm run verify` runs these after the build, so a
 * failing check fails verification.
 *
 * Checks:
 * 1. Top bar at most 72 px high.
 * 2. Top bar content edges equal the page content edges (within 1 px).
 * 3. No visible text under 13 px (chart ticks are drawn on canvas and are not checked).
 * 4. Navigation font size at most body font size + 1 px.
 * 5. KPI values (marked `data-kpi`) at least 32 px.
 * 6. No horizontal page scroll.
 * 7. The primary card (marked `data-primary-card`) at least 560 px high.
 */

const PAGES: [string, string][] = [
  ['Home', '/'],
  ['Market Overview', '/markets'],
  ['Company Intelligence', '/intelligence'],
  ['Compare & Ask', '/compare?ids=TCS,INFY'],
  ['Financial Terms', '/terms'],
  ['Virtual Portfolio', '/portfolio'],
];

interface Measures {
  headerHeight: number;
  headerLeft: number;
  headerRight: number;
  contentLeft: number;
  contentRight: number;
  smallText: string[];
  navFont: number;
  bodyFont: number;
  kpiFonts: number[];
  hScroll: boolean;
  primaryHeights: number[];
}

async function measure(page: Page): Promise<Measures> {
  return page.evaluate(() => {
    const visible = (el: Element) => {
      const r = el.getBoundingClientRect();
      const cs = getComputedStyle(el);
      return r.width > 0 && r.height > 0 && cs.visibility !== 'hidden' && cs.display !== 'none' && Number(cs.opacity) > 0;
    };
    const contentBox = (el: Element) => {
      const r = el.getBoundingClientRect();
      const cs = getComputedStyle(el);
      return { left: r.left + parseFloat(cs.paddingLeft), right: r.right - parseFloat(cs.paddingRight) };
    };

    const header = document.querySelector('[data-testid="top-bar"]')!;
    const headerInner = header.firstElementChild!;
    const hb = contentBox(headerInner);
    const main = document.querySelector('main')!;
    const mb = contentBox(main);

    const textEls = [...document.body.querySelectorAll('*')].filter((el) => {
      if (!visible(el) || el.closest('svg, canvas, [aria-hidden="true"]')) return false;
      return [...el.childNodes].some((n) => n.nodeType === 3 && (n.textContent || '').trim().length > 0);
    });
    const smallText = textEls
      .filter((el) => parseFloat(getComputedStyle(el).fontSize) < 13)
      .map((el) => `${getComputedStyle(el).fontSize} "${(el.textContent || '').trim().slice(0, 40)}"`);

    const weights: Record<string, number> = {};
    textEls
      .filter((el) => main.contains(el))
      .forEach((el) => {
        const fs = getComputedStyle(el).fontSize;
        weights[fs] = (weights[fs] || 0) + (el.textContent || '').trim().length;
      });
    const body = Object.entries(weights).sort((a, b) => b[1] - a[1])[0];

    const navBtn = document.querySelector('[data-testid="nav-capsule"] li button')!;
    const kpiFonts = [...document.querySelectorAll('[data-kpi]')]
      .filter(visible)
      .map((el) => parseFloat(getComputedStyle(el).fontSize));
    const primaryHeights = [...document.querySelectorAll('[data-primary-card]')]
      .filter(visible)
      .map((el) => Math.round(el.getBoundingClientRect().height));

    return {
      headerHeight: Math.round(header.getBoundingClientRect().height),
      headerLeft: hb.left,
      headerRight: hb.right,
      contentLeft: mb.left,
      contentRight: mb.right,
      smallText,
      navFont: parseFloat(getComputedStyle(navBtn).fontSize),
      bodyFont: body ? parseFloat(body[0]) : 0,
      kpiFonts,
      hScroll: document.scrollingElement!.scrollWidth > window.innerWidth,
      primaryHeights,
    };
  });
}

for (const theme of ['dark', 'light'] as const) {
  test.describe(`Proportions (${theme})`, () => {
    test.use({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });

    for (const [name, path] of PAGES) {
      test(`${name}`, async ({ page }, testInfo) => {
        test.skip(testInfo.project.name !== 'desktop', 'Measured once, at 1440 x 900');
        await page.addInitScript((t) => localStorage.setItem('regintel_theme', t), theme);
        await page.goto(path);
        await page.getByTestId('top-bar').waitFor();
        await page.waitForSelector('[data-primary-card]', { timeout: 20000 });
        await page.waitForTimeout(1500);
        const m = await measure(page);
        if (process.env.PROPORTIONS_DEBUG) console.log(name, theme, JSON.stringify(m));

        expect(m.headerHeight, 'top bar height').toBeLessThanOrEqual(72);
        expect(Math.abs(m.headerLeft - m.contentLeft), 'left edges').toBeLessThanOrEqual(1);
        expect(Math.abs(m.headerRight - m.contentRight), 'right edges').toBeLessThanOrEqual(1);
        expect(m.smallText, 'text under 13 px').toEqual([]);
        expect(m.navFont, 'nav font vs body font').toBeLessThanOrEqual(m.bodyFont + 1);
        for (const f of m.kpiFonts) expect(f, 'KPI font size').toBeGreaterThanOrEqual(32);
        expect(m.hScroll, 'horizontal page scroll').toBe(false);
        expect(m.primaryHeights.length, 'a primary card is marked').toBeGreaterThan(0);
        expect(Math.max(...m.primaryHeights), 'primary card height').toBeGreaterThanOrEqual(560);
      });
    }
  });
}
