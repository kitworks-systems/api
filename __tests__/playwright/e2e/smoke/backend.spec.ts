import { test, expect } from '@playwright/test';
import { collectJsErrors, expectNoErrorDialog, openBackend } from '../helpers/actions';

test.use({ viewport: { width: 1600, height: 900 } });

const listMenus = [
  { xmlid: 'kw_api.kw_api_kw_api_key_menu', title: 'API keys' },
  { xmlid: 'kw_api.kw_api_kw_api_token_menu', title: 'API token' },
  { xmlid: 'kw_api_custom_endpoint.kw_api_custom_endpoint_menu', title: 'Custom Endpoint' },
];

test('API menu and every submenu open without errors', async ({ page }) => {
  const jsErrors = collectJsErrors(page);
  const apiSection = page.locator('.o_menu_sections [data-menu-xmlid="kw_api.kw_api_main_menu"]');

  async function openSubmenu(xmlid: string) {
    await apiSection.click();
    await page.locator(`.o-dropdown--menu [data-menu-xmlid="${xmlid}"]`).click();
  }

  await openBackend(page, '/odoo/settings');
  await expect(apiSection).toBeVisible();

  for (const menu of listMenus) {
    await test.step(menu.title, async () => {
      await openSubmenu(menu.xmlid);
      await expect(page.locator('.o_breadcrumb')).toContainText(menu.title);
      await expect(page.locator('.o_list_view')).toBeVisible();
      await expectNoErrorDialog(page);
    });
  }

  await test.step('API Settings', async () => {
    await openSubmenu('kw_api.kws_api_res_config_settings_menu');
    await expect(page.locator('.o_field_widget[name="kw_api_token_prefix"] input')).toHaveValue(
      'access_token_',
    );
    await expectNoErrorDialog(page);
  });

  await test.step('Swagger opens in a new tab', async () => {
    const popupPromise = page.waitForEvent('popup');
    await openSubmenu('kw_api_swagger.kw_swagger_menu');
    const popup = await popupPromise;
    await expect(popup).toHaveURL(/\/kw_api\/swagger/);
    await expect(popup.locator('.swagger-ui .info .title')).toContainText('Swagger API documentation');
    await popup.close();
  });

  expect(jsErrors).toEqual([]);
});
