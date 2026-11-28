import { defineConfig } from '@playwright/test';

/** Auth flows only. Run through e2e/run-auth-e2e.mjs, which starts the isolated test API. */
export default defineConfig({
  testDir: '.',
  testMatch: ['auth-roles.spec.ts', 'admin-console.spec.ts', 'admin-users.spec.ts', 'glossary-editing.spec.ts'],
  timeout: 60000,
  fullyParallel: false,
  workers: 1,
  reporter: 'list',
  use: {
    baseURL: process.env.E2E_BASE_URL || 'http://localhost:5174',
    trace: 'off',
    channel: 'chrome',
    viewport: { width: 1440, height: 900 },
    deviceScaleFactor: 1,
  },
});
