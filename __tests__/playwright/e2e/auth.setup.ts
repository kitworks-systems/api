import { test as setup, expect } from '@playwright/test';

const authFile = 'playwright/.auth/admin.json';

setup('authenticate: admin login, save storageState', async ({ page }) => {
  const db = process.env.ODOO_DB;

  await setup.step('Open login page', async () => {
    await page.goto('/web/login', { waitUntil: 'domcontentloaded' });
  });

  await setup.step('Database selector guard', async () => {
    if (!page.url().includes('/web/database/selector')) {
      return;
    }

    if (db) {
      await page.getByRole('link', { name: db }).click();
    } else {
      await page.locator('a[href*="/web?db="]').first().click();
    }

    await page.waitForLoadState('networkidle');
    await page.goto('/web/login', { waitUntil: 'domcontentloaded' });
  });

  await setup.step('Submit credentials', async () => {
    await page.locator('input[name="login"]').fill('admin');
    await page.locator('input[name="password"]').fill('admin');
    await Promise.all([
      page.waitForNavigation(),
      page.getByRole('button', { name: 'Log in' }).click(),
    ]);
  });

  await setup.step('Assert backend loaded', async () => {
    await expect(page.locator('.o_main_navbar')).toBeVisible({ timeout: 150_000 });
  });

  await setup.step('Persist authenticated session', async () => {
    await page.context().storageState({ path: authFile });
  });
});
