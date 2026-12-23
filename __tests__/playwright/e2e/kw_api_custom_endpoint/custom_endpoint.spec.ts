import { expect, type APIRequestContext } from '@playwright/test';
import { bearer, CATEGORY_MODEL, issueToken, test } from '../helpers/api';
import { expectNoErrorDialog, openBackend } from '../helpers/actions';
import { callKw, unique } from '../helpers/rpc';

function createCategory(request: APIRequestContext, code: string) {
  return callKw<number>(request, CATEGORY_MODEL, 'create', [{ name: `name ${code}`, code }]);
}

function readCategories(request: APIRequestContext, code: string) {
  return callKw<{ id: number; name: string }[]>(request, CATEGORY_MODEL, 'search_read', [
    [['code', '=', code]],
    ['name'],
  ]);
}

test('an endpoint built in the UI serves records to a token holder', async ({ page, request, api }) => {
  const apiName = unique('e2e_ui_endpoint');
  const code = unique('ui');
  const recordId = await createCategory(request, code);

  await test.step('Fill the endpoint form', async () => {
    await openBackend(page, '/odoo/action-kw_api_custom_endpoint.kw_api_custom_endpoint_act_window');
    await page.locator('.o_list_button_add').click();

    await page.locator('.o_field_widget[name="model_id"] input').fill('KW API Test Category');
    await page.locator('.o-autocomplete--dropdown-item', { hasText: 'KW API Test Category' }).first().click();
    await expect(page.locator('.o_field_widget[name="api_name"] input')).toHaveValue(CATEGORY_MODEL);
    await page.locator('.o_field_widget[name="name"] input').fill(apiName);
    await page.locator('.o_field_widget[name="api_name"] input').fill(apiName);

    await page.getByRole('tab', { name: 'Requirements' }).click();
    await page.locator('.o_field_widget[name="is_api_key_required"] input').uncheck();

    await page.getByRole('tab', { name: 'Fields' }).click();
    await page.locator('.o_field_widget[name="field_ids"] .o_field_x2many_list_row_add a').click();
    const dialog = page.locator('.modal');
    await dialog.locator('.o_field_widget[name="model_field_id"] input').fill('Name');
    await dialog.locator('.o-autocomplete--dropdown-item', { hasText: /^Name/ }).first().click();
    await dialog.locator('.o_form_button_save').click();
    await expect(dialog).toHaveCount(0);
  });

  await test.step('Save the endpoint', async () => {
    await page.locator('.o_form_button_save').click();
    await expect(page.locator('.o_field_widget[name="url"]')).toContainText(`/kw_api/custom/${apiName}`);
    await expectNoErrorDialog(page);
  });

  await test.step('Call the new endpoint', async () => {
    const token = await issueToken(api);
    const response = await api.get(`/kw_api/custom/${apiName}/${recordId}`, { headers: bearer(token.name) });
    expect(response.status()).toBe(200);
    expect((await response.json()).content).toMatchObject({ id: recordId, name: `name ${code}` });
  });

  const endpointIds = await callKw<number[]>(request, 'kw.api.custom.endpoint', 'search', [
    [['api_name', '=', apiName]],
  ]);
  await callKw(request, 'kw.api.custom.endpoint', 'unlink', [endpointIds]);
  await callKw(request, CATEGORY_MODEL, 'unlink', [[recordId]]);
});

test('a token holder creates, lists and gets records', async ({ request, api, createEndpoint }) => {
  const endpoint = await createEndpoint({ is_api_key_required: false, is_create_enabled: true });
  const token = await issueToken(api);
  const headers = bearer(token.name);
  const code = unique('crud');
  let recordId = 0;

  await test.step('Create', async () => {
    const response = await api.post(endpoint.url, { headers, data: { name: `created ${code}`, code } });
    expect(response.status()).toBe(200);
    const body = await response.json();
    expect(body.content).toMatchObject({ name: `created ${code}`, code });
    recordId = body.content.id;
    expect(await readCategories(request, code)).toEqual([{ id: recordId, name: `created ${code}` }]);
  });

  await test.step('List with a search filter', async () => {
    const response = await api.get(`${endpoint.url}?code=${code}`, { headers });
    expect(response.status()).toBe(200);
    const body = await response.json();
    expect(body).toMatchObject({ totalElements: 1, numberOfElements: 1, number: 0, last: true });
    expect(body.content).toEqual([expect.objectContaining({ id: recordId, code })]);
  });

  await test.step('Get by id', async () => {
    const response = await api.get(`${endpoint.url}/${recordId}`, { headers });
    expect(response.status()).toBe(200);
    expect((await response.json()).content).toMatchObject({ id: recordId, name: `created ${code}`, code });
  });

  await callKw(request, CATEGORY_MODEL, 'unlink', [[recordId]]);
});

test('disabled operations answer 403 and change nothing', async ({ request, api, createEndpoint }) => {
  const endpoint = await createEndpoint({ is_api_key_required: false });
  const listDisabled = await createEndpoint({ is_api_key_required: false, is_list_enabled: false });
  const token = await issueToken(api);
  const headers = bearer(token.name);
  const code = unique('readonly');
  const recordId = await createCategory(request, code);

  const attempts = [
    { response: await api.post(endpoint.url, { headers, data: { name: 'new', code } }), operation: 'Create' },
    { response: await api.post(`${endpoint.url}/${recordId}`, { headers, data: { name: 'changed' } }), operation: 'Update' },
    { response: await api.delete(`${endpoint.url}/${recordId}`, { headers }), operation: 'Delete' },
    { response: await api.get(listDisabled.url, { headers }), operation: 'List' },
  ];

  for (const { response, operation } of attempts) {
    expect(response.status(), operation).toBe(403);
    expect(await response.json()).toEqual({
      error: { code: 'forbidden', message: `403: ${operation} forbidden` },
    });
  }
  expect(await readCategories(request, code)).toEqual([{ id: recordId, name: `name ${code}` }]);

  await callKw(request, CATEGORY_MODEL, 'unlink', [[recordId]]);
});

test('a token protected endpoint refuses missing and unknown tokens', async ({ api, createEndpoint }) => {
  const endpoint = await createEndpoint({ is_api_key_required: false });

  for (const headers of [{}, bearer(unique('not_a_token'))]) {
    const response = await api.get(endpoint.url, { headers });
    expect(response.status()).toBe(401);
    const body = await response.json();
    expect(body.code).toBe('auth_error');
    expect(body.content).toBeUndefined();
  }
});

test('an API key protected endpoint accepts only the generated key', async ({ request, api, createEndpoint }) => {
  const [adminId] = await callKw<number[]>(request, 'res.users', 'search', [[['login', '=', 'admin']]]);
  const endpoint = await createEndpoint({ is_token_required: false, run_as_user_id: adminId });
  const keyName = unique('e2e_endpoint_key');
  const keyId = await callKw<number>(request, 'kw.api.key', 'create', [
    { name: keyName, code: keyName, is_ip_required: false },
  ]);
  const action = await callKw<{ context: { default_key_plain: string } }>(
    request,
    'kw.api.key',
    'action_generate_api_key',
    [[keyId]],
  );

  const accepted = await api.get(endpoint.url, { headers: bearer(action.context.default_key_plain) });
  expect(accepted.status()).toBe(200);
  expect(Array.isArray((await accepted.json()).content)).toBe(true);

  for (const headers of [{}, bearer(unique('not_a_key'))]) {
    const refused = await api.get(endpoint.url, { headers });
    expect(refused.status()).toBe(401);
    expect((await refused.json()).code).toBe('auth_error');
  }

  await callKw(request, 'kw.api.key', 'unlink', [[keyId]]);
});
