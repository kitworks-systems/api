import { expect, type Page } from '@playwright/test';

export async function openBackend(page: Page, path = '/odoo'): Promise<void> {
  await page.goto(`${path}?debug=1`, { waitUntil: 'domcontentloaded' });
  await expect(page.locator('.o_main_navbar')).toBeVisible({ timeout: 150_000 });
}

export async function expectNoErrorDialog(page: Page): Promise<void> {
  await expect(page.locator('.o_error_dialog')).toHaveCount(0);
}

export function collectJsErrors(page: Page): string[] {
  const errors: string[] = [];
  page.context().on('weberror', (webError) => errors.push(webError.error().message));
  page.context().on('console', (message) => {
    if (message.type() === 'error') {
      errors.push(message.text());
    }
  });
  return errors;
}
