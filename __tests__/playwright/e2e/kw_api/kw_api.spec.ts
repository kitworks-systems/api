import { expect, type APIRequestContext } from '@playwright/test';
import { bearer, issueToken, test } from '../helpers/api';
import { expectNoErrorDialog, openBackend } from '../helpers/actions';
import { callKw, unique } from '../helpers/rpc';

const KEY_REQUIRED_PARAM = 'kw_api.kw_api_key_attachment_required';

function uploadFile(api: APIRequestContext, name: string, content: string, headers: Record<string, string>) {
  return api.post('/kw_api/attachment', {
    headers,
    multipart: { file: { name, mimeType: 'text/plain', buffer: Buffer.from(content) } },
  });
}

test.describe('kw_api: API key protected attachments', () => {
  test.describe.configure({ mode: 'serial' });

  let previousValue: string | false;

  test.beforeEach(async ({ request }) => {
    previousValue = await callKw<string | false>(request, 'ir.config_parameter', 'get_param', [KEY_REQUIRED_PARAM]);
    await callKw(request, 'ir.config_parameter', 'set_param', [KEY_REQUIRED_PARAM, 'True']);
  });

  test.afterEach(async ({ request }) => {
    await callKw(request, 'ir.config_parameter', 'set_param', [KEY_REQUIRED_PARAM, previousValue]);
  });

  test('a key generated in the UI is revealed once and uploads and reads a file', async ({
    page,
    request,
    api,
  }) => {
    const keyName = unique('e2e_key');
    const content = `payload of ${keyName}`;
    let plain = '';

    await test.step('Create the key and generate its value', async () => {
      await openBackend(page, '/odoo/action-kw_api.kw_api_kw_api_key_act_window');
      await page.locator('.o_list_button_add').click();
      await page.locator('.o_field_widget[name="name"] input').fill(keyName);
      await page.locator('.o_field_widget[name="code"] input').fill(keyName);
      await page.locator('.o_field_widget[name="is_ip_required"] input').uncheck();
      await page.locator('button[name="action_generate_api_key"]').click();

      const revealed = page.locator('.modal .o_field_widget[name="key_plain"]');
      await expect(revealed).toHaveText(/[\w-]{160}/);
      plain = (await revealed.innerText()).match(/[\w-]{160}/)![0];
      await expectNoErrorDialog(page);
    });

    await test.step('Only the preview stays on the record', async () => {
      await page.locator('.modal footer button[special="cancel"]').click();
      await expect(page.locator('.modal')).toHaveCount(0);
      const preview = `${plain.slice(0, 4)}...${plain.slice(-4)}`;
      await expect(page.locator('.o_field_widget[name="api_key"]')).toContainText(preview);
      const [stored] = await callKw<{ api_key: string }[]>(request, 'kw.api.key', 'search_read', [
        [['name', '=', keyName]],
        ['api_key'],
      ]);
      expect(stored.api_key).toBe(preview);
    });

    let fileId = 0;

    await test.step('Upload is refused without the key and accepted with it', async () => {
      const anonymous = await uploadFile(api, `${keyName}.txt`, content, {});
      expect(anonymous.status()).toBe(401);

      const accepted = await uploadFile(api, `${keyName}.txt`, content, bearer(plain));
      expect(accepted.status()).toBe(200);
      const body = await accepted.json();
      expect(body.originalFileName).toBe(`${keyName}.txt`);
      expect(body.sizeKb).toBe(content.length);
      fileId = body.id;
    });

    await test.step('The stored file is returned only to the key holder', async () => {
      const anonymous = await api.get(`/kw_api/attachment/${fileId}`);
      expect(anonymous.status()).toBe(401);

      const response = await api.get(`/kw_api/attachment/${fileId}`, { headers: bearer(plain) });
      expect(response.status()).toBe(200);
      const body = await response.json();
      expect(body.fileData).toContain(Buffer.from(content).toString('base64'));
      expect(body.fileUrl).toContain(`/web/`);
    });

    await callKw(request, 'ir.attachment', 'unlink', [[fileId]]);
    const keyIds = await callKw<number[]>(request, 'kw.api.key', 'search', [[['name', '=', keyName]]]);
    await callKw(request, 'kw.api.key', 'unlink', [keyIds]);
  });

  test('an unknown API key is refused and nothing is stored', async ({ request, api }) => {
    const fileName = `${unique('e2e_refused')}.txt`;
    const response = await uploadFile(api, fileName, 'refused', bearer(unique('not_a_key')));

    expect(response.status()).toBe(401);
    expect(await response.json()).toMatchObject({
      code: 'auth_error',
      message: expect.stringContaining('API-key'),
    });
    expect(await callKw<number>(request, 'ir.attachment', 'search_count', [[['name', '=', fileName]]])).toBe(0);
  });
});

test.describe('kw_api: token lifecycle', () => {
  test('a token is issued, refreshed and revoked', async ({ api }) => {
    const issued = await issueToken(api);
    expect(issued.name).toMatch(/[0-9a-f]{64}$/);
    expect(issued.refresh_token).toMatch(/[0-9a-f]{64}$/);
    expect(issued.refresh_token).not.toBe(issued.name);
    expect(issued.is_expired).toBe(false);
    expect(issued.is_refresh_token_expired).toBe(false);

    const refresh = await api.post('/kw_api/auth/token/refresh', {
      data: { refreshToken: issued.refresh_token },
    });
    expect(refresh.status()).toBe(200);
    const refreshed = await refresh.json();
    expect(refreshed.name).not.toBe(issued.name);
    expect(refreshed.refresh_token).not.toBe(issued.refresh_token);

    const reusedRefresh = await api.post('/kw_api/auth/token/refresh', {
      data: { refreshToken: issued.refresh_token },
    });
    expect(reusedRefresh.status()).toBe(400);
    expect((await reusedRefresh.json()).error.message).toBe('Wrong token');

    const oldToken = await api.delete('/kw_api/auth/token', { headers: bearer(issued.name) });
    expect(oldToken.status()).toBe(401);

    const revoke = await api.delete('/kw_api/auth/token', { headers: bearer(refreshed.name) });
    expect(revoke.status()).toBe(200);
    expect((await revoke.json()).message).toBe('Token has been successfully deleted');

    const revoked = await api.delete('/kw_api/auth/token', { headers: bearer(refreshed.name) });
    expect(revoked.status()).toBe(401);
    expect((await revoked.json()).code).toBe('auth_error');
  });

  test('a wrong password does not issue a token', async ({ api }) => {
    const response = await api.post('/kw_api/auth/token', {
      data: { login: 'admin', password: unique('wrong') },
    });

    expect(response.status()).toBe(400);
    expect(await response.json()).toEqual({
      error: { code: 'auth_error', message: 'Wrong login / password' },
    });
  });
});
