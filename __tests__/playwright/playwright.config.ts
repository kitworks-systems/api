import { defineConfig, devices } from '@playwright/test';

const baseURL = process.env.ODOO_BASE_URL || 'http://localhost:8069';

export default defineConfig({
  testDir: './e2e',
  fullyParallel: true,
  retries: process.env.CI ? 2 : 0,
  timeout: 180_000,
  reporter: process.env.CI
    ? [
        ['github'],
        ['list', { printSteps: true }],
        ['html', { open: 'never' }],
      ]
    : [
        ['list', { printSteps: true }],
        ['html', { open: 'never' }],
      ],
  outputDir: 'test-results',
  use: {
    baseURL,
    navigationTimeout: 150_000,
    actionTimeout: 30_000,
    trace: 'on-first-retry',
    screenshot: 'only-on-failure',
    video: 'retain-on-failure',
  },
  projects: [
    { name: 'setup', testMatch: /auth\.setup\.ts/ },
    {
      name: 'chromium',
      use: {
        ...devices['Desktop Chrome'],
        storageState: 'playwright/.auth/admin.json',
      },
      dependencies: ['setup'],
      testIgnore: /auth\.setup\.ts/,
    },
  ],
});
