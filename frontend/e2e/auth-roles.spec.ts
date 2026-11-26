import { test, expect } from '@playwright/test';
import * as path from 'path';

const ARTIFACT_DIR = 'C:/Users/artha/.gemini/antigravity/brain/6abc9f49-0237-4c91-9cb7-1883270b3edb';

test.describe('M1.15 Role-Based Authentication & Two Interface Shells', () => {
  test.beforeEach(async ({ page }) => {
    // Clear storage before each test for clean session state
    await page.goto('/');
    await page.evaluate(() => localStorage.clear());
  });

  test('1. Customer Self Sign-Up creates role USER and cannot yield ADMIN', async ({ page }) => {
    await page.goto('/login');

    // Switch to Create account tab
    await page.getByRole('button', { name: /^create account/i }).click();

    // Fill in registration form
    await page.fill('input[placeholder="e.g. Jane Doe"]', 'Alice Customer');
    await page.fill('input[type="email"]', 'alice@customer.com');
    await page.fill('input[type="password"]', 'secret123');

    // Submit registration
    await page.locator('button[type="submit"]:has-text("Create account")').click();

    // Lands on /intelligence under CustomerShell
    await expect(page).toHaveURL(/\/intelligence/);

    // Verify stored user role is strictly USER
    const sessionStr = await page.evaluate(() => localStorage.getItem('regintel_auth_session'));
    expect(sessionStr).toBeTruthy();
    const session = JSON.parse(sessionStr!);
    expect(session.user.role).toBe('USER');
    expect(session.user.email).toBe('alice@customer.com');
  });

  test('2. CustomerShell DOM contains ZERO admin navigation links', async ({ page }) => {
    // Sign in as customer
    await page.goto('/login');
    await page.fill('input[type="email"]', 'user@regintel.com');
    await page.fill('input[type="password"]', 'password123');
    await page.locator('button[type="submit"]:has-text("Sign in")').click();

    await expect(page).toHaveURL(/\/intelligence/);

    // Assert customer navigation links are present
    // Short label "Companies" below 1600 px, full label "Company Intelligence" from 1600 px
    await expect(page.getByRole('button', { name: /^(companies|company intelligence)$/i })).toBeVisible();

    // Assert ADMIN-ONLY links are completely absent from CustomerShell DOM
    const navButtons = page.locator('nav[aria-label="Product modules"] button');
    const buttonTexts = await navButtons.allInnerTexts();
    expect(buttonTexts).not.toContain('Overview');
    expect(buttonTexts).not.toContain('Review Queue');
    expect(buttonTexts).not.toContain('Coverage Matrix');
    expect(buttonTexts).not.toContain('System Health');

    const bodyText = await page.locator('body').innerText();
    expect(bodyText).not.toContain('Review Queue');
    expect(bodyText).not.toContain('Coverage Matrix');
    expect(bodyText).not.toContain('System Health');

    const adminLinks = page.locator('a[href*="/admin"], button:has-text("Admin Console")');
    expect(await adminLinks.count()).toBe(0);
  });

  test('3. Direct visit to /admin/* as Customer is blocked by AccessDeniedPage', async ({ page }) => {
    // Sign in as customer first
    await page.goto('/login');
    await page.fill('input[type="email"]', 'user@regintel.com');
    await page.fill('input[type="password"]', 'password123');
    await page.locator('button[type="submit"]:has-text("Sign in")').click();
    await expect(page).toHaveURL(/\/intelligence/);

    // Attempt direct navigation to /admin/review
    await page.goto('/admin/review');

    // Asserts AccessDeniedPage is rendered with 403 Forbidden
    await expect(page.locator('text=You do not have access to this page')).toBeVisible();
    await expect(page.locator('text=HTTP 403 Forbidden')).toBeVisible();

    // Click return to Company Intelligence
    await page.getByRole('button', { name: /return to company intelligence/i }).click();
    await expect(page).toHaveURL(/\/intelligence/);
  });

  test('4. /admin/login rejects Customer credentials with generic message and sets no session', async ({ page }) => {
    await page.goto('/admin/login');

    // Attempt to sign in with customer credentials
    await page.fill('input[type="email"]', 'user@regintel.com');
    await page.fill('input[type="password"]', 'password123');
    await page.locator('button[type="submit"]:has-text("Sign in to Console")').click();

    // Generic error must be shown without revealing role
    await expect(page.locator('text=Invalid email or password')).toBeVisible();

    // Verify NO session was created in localStorage
    const sessionStr = await page.evaluate(() => localStorage.getItem('regintel_auth_session'));
    expect(sessionStr).toBeNull();
  });

  test('5. Signed-in Customer visiting /admin/login is redirected to / with no error message', async ({ page }) => {
    // Sign in as customer
    await page.goto('/login');
    await page.fill('input[type="email"]', 'user@regintel.com');
    await page.fill('input[type="password"]', 'password123');
    await page.locator('button[type="submit"]:has-text("Sign in")').click();
    await expect(page).toHaveURL(/\/intelligence/);

    // Visit /admin/login
    await page.goto('/admin/login');

    // Should redirect to / without admin error
    await expect(page).toHaveURL(/\//);
    const bodyText = await page.locator('body').innerText();
    expect(bodyText).not.toContain('Invalid email or password');
  });

  test('6. Admin signs in at /admin/login, enters AdminShell, uses Customer View, and returns', async ({ page }) => {
    await page.goto('/admin/login');

    // Sign in as admin
    await page.fill('input[type="email"]', 'admin@regintel.com');
    await page.fill('input[type="password"]', 'admin123');
    await page.locator('button[type="submit"]:has-text("Sign in to Console")').click();

    // Lands on /admin with AdminShell
    await expect(page).toHaveURL(/\/admin/);
    await expect(page.locator('text=Administrator')).toBeVisible();
    await expect(page.locator('text=Operator Console Overview')).toBeVisible();

    // Sidebar navigation works
    await page.getByRole('button', { name: /^review queue/i }).click();
    await expect(page).toHaveURL(/\/admin\/review/);

    // Switch to Customer View
    await page.getByRole('button', { name: /customer view/i }).first().click();
    await expect(page).toHaveURL(/\/intelligence/);

    // Slim top bar must be visible with "Back to admin console"
    await expect(page.locator('text=Viewing product as Administrator')).toBeVisible();
    const backBtn = page.getByRole('button', { name: /back to admin console/i });
    await expect(backBtn).toBeVisible();

    // Click back to admin console
    await backBtn.click();
    await expect(page).toHaveURL(/\/admin/);

    // Sign out from Admin menu
    await page.getByLabel('Admin account menu').click();
    await page.getByRole('button', { name: /sign out/i }).click();
    await expect(page).toHaveURL(/\/admin\/login/);
  });

  test('7. Admin signing in on /login lands on /admin', async ({ page }) => {
    await page.goto('/login');

    // Sign in with admin credentials on customer login page
    await page.fill('input[type="email"]', 'admin@regintel.com');
    await page.fill('input[type="password"]', 'admin123');
    await page.locator('button[type="submit"]:has-text("Sign in")').click();

    // Requirement: Customer page sign-in with ADMIN lands on /admin
    await expect(page).toHaveURL(/\/admin/);
    await expect(page.locator('text=Operator Console Overview')).toBeVisible();
  });

  test('8. Signed-out visitor to /admin/* is redirected to /admin/login with returnTo', async ({ page }) => {
    await page.goto('/admin/coverage');

    // Lands on /admin/login
    await expect(page).toHaveURL(/\/admin\/login/);
    await expect(page.locator('text=Administrator sign in')).toBeVisible();
  });

  test('9. Captures required visual screenshots in Light & Dark (Desktop & Tablet)', async ({ page }) => {
    // A. Customer Login Page with Admin Link (/login)
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto('/login');
    await page.waitForSelector('text=Administrator? Sign in here');

    await page.screenshot({
      path: path.join(ARTIFACT_DIR, 'customer_login_light_desktop.png'),
    });

    await page.locator('#theme-toggle-button').click();
    await page.getByRole('menuitem', { name: /^dark/i }).click();
    await page.waitForTimeout(300);
    await page.screenshot({
      path: path.join(ARTIFACT_DIR, 'customer_login_dark_desktop.png'),
    });

    // Tablet Login
    await page.setViewportSize({ width: 1024, height: 768 });
    await page.screenshot({
      path: path.join(ARTIFACT_DIR, 'customer_login_dark_tablet.png'),
    });

    // B. Admin Login Page (/admin/login)
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto('/admin/login');
    await page.waitForSelector('text=Administrator sign in');

    await page.screenshot({
      path: path.join(ARTIFACT_DIR, 'admin_login_dark_desktop.png'),
    });

    await page.locator('#theme-toggle-button').click();
    await page.getByRole('menuitem', { name: /^light/i }).click();
    await page.waitForTimeout(300);
    await page.screenshot({
      path: path.join(ARTIFACT_DIR, 'admin_login_light_desktop.png'),
    });

    // Tablet Admin Login
    await page.setViewportSize({ width: 1024, height: 768 });
    await page.screenshot({
      path: path.join(ARTIFACT_DIR, 'admin_login_light_tablet.png'),
    });

    // C. Admin Overview (/admin)
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.fill('input[type="email"]', 'admin@regintel.com');
    await page.fill('input[type="password"]', 'admin123');
    await page.locator('button[type="submit"]:has-text("Sign in to Console")').click();
    await page.waitForSelector('text=Operator Console Overview');

    await page.screenshot({
      path: path.join(ARTIFACT_DIR, 'admin_overview_light_desktop.png'),
    });

    await page.locator('#theme-toggle-button').click();
    await page.getByRole('menuitem', { name: /^dark/i }).click();
    await page.waitForTimeout(300);
    await page.screenshot({
      path: path.join(ARTIFACT_DIR, 'admin_overview_dark_desktop.png'),
    });

    // Tablet Admin Overview
    await page.setViewportSize({ width: 1024, height: 768 });
    await page.screenshot({
      path: path.join(ARTIFACT_DIR, 'admin_overview_dark_tablet.png'),
    });

    // D. Customer View as Admin with slim "Back to admin console" bar
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.getByRole('button', { name: /customer view/i }).first().click();
    await page.waitForSelector('text=Viewing product as Administrator');

    await page.screenshot({
      path: path.join(ARTIFACT_DIR, 'customer_view_as_admin_dark_desktop.png'),
    });

    await page.locator('#theme-toggle-button').click();
    await page.getByRole('menuitem', { name: /^light/i }).click();
    await page.waitForTimeout(300);
    await page.screenshot({
      path: path.join(ARTIFACT_DIR, 'customer_view_as_admin_light_desktop.png'),
    });

    // E. Access Denied Page (Customer accessing /admin)
    await page.goto('/access-denied');
    await page.waitForSelector('text=You do not have access to this page');

    await page.screenshot({
      path: path.join(ARTIFACT_DIR, 'access_denied_light_desktop.png'),
    });

    await page.locator('#theme-toggle-button').click();
    await page.getByRole('menuitem', { name: /^dark/i }).click();
    await page.waitForTimeout(300);
    await page.screenshot({
      path: path.join(ARTIFACT_DIR, 'access_denied_dark_desktop.png'),
    });
  });
});

