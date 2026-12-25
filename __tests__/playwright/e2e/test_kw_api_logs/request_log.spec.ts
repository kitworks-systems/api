import { expect, type APIRequestContext } from '@playwright/test';
import { bearer, issueToken, test } from '../helpers/api';
import { expectNoErrorDialog, openBackend } from '../helpers/actions';
import { callKw, unique } from '../helpers/rpc';

type LogRow = {
  code: string;
  method: string;
  login: string | false;
  process_time: string | false;
  log_process_time: number;
  request_body: string | false;
  response_body: string | false;
};

function readLogs(request: APIRequestContext, urlPart: string) {
  return callKw<LogRow[]>(
    request,
    'kw.http.request.log',
    'search_read',
    [
      [['name', 'like', urlPart]],
      ['code', 'method', 'login', 'process_time', 'log_process_time', 'request_body', 'response_body'],
    ],
    { order: 'id' },
  );
}

test.describe.configure({ mode: 'serial' });

let grantedUserId = 0;
let logViewerGroupId = 0;

test.beforeEach(async ({ request }) => {
  [, logViewerGroupId] = await callKw<[string, number]>(request, 'ir.model.data', 'check_object_reference', [
    'kw_http_request_log',
    'group_log_viewer',
  ]);
  const [adminId] = await callKw<number[]>(request, 'res.users', 'search', [
    [['login', '=', 'admin'], ['groups_id', 'not in', [logViewerGroupId]]],
  ]);
  grantedUserId = adminId ?? 0;
  if (grantedUserId) {
    await callKw(request, 'res.users', 'write', [[grantedUserId], { groups_id: [[4, logViewerGroupId]] }]);
  }
});

test.afterEach(async ({ request }) => {
  if (grantedUserId) {
    await callKw(request, 'res.users', 'write', [[grantedUserId], { groups_id: [[3, logViewerGroupId]] }]);
  }
});

test('endpoint calls are logged with status, login and process time', async ({
  page,
  request,
  api,
  createEndpoint,
}) => {
  const endpoint = await createEndpoint({ is_api_key_required: false });
  const token = await issueToken(api);

  expect((await api.get(endpoint.url, { headers: bearer(token.name) })).status()).toBe(200);
  expect((await api.get(endpoint.url)).status()).toBe(401);

  await test.step('Log records', async () => {
    const logs = await readLogs(request, endpoint.apiName);
    expect(logs).toHaveLength(2);
    expect(logs[0]).toMatchObject({ code: '200', method: 'GET', login: 'admin' });
    expect(logs[0].response_body).toContain('totalElements');
    expect(logs[1]).toMatchObject({ code: '401', method: 'GET', login: '' });
    for (const log of logs) {
      expect(log.process_time).toBeTruthy();
      expect(log.log_process_time).toBeGreaterThanOrEqual(0);
    }
  });

  await test.step('Logs are reachable from the endpoint form', async () => {
    await openBackend(
      page,
      `/odoo/action-kw_api_custom_endpoint.kw_api_custom_endpoint_act_window/${endpoint.id}`,
    );
    const button = page.locator('button[name="action_view_logs"]');
    await expect(button).toContainText('2');
    await button.click();
    await expect(page.locator('.o_list_view .o_data_row')).toHaveCount(2);
    await expect(page.locator('.o_data_cell[name="code"]').filter({ hasText: '200' })).toHaveCount(1);
    await expect(page.locator('.o_data_cell[name="code"]').filter({ hasText: '401' })).toHaveCount(1);
    await expectNoErrorDialog(page);
  });
});

test('the token request is logged without the password or the token', async ({ request, api }) => {
  const marker = unique('auth_log');

  const response = await api.post(`/kw_api/auth/token?e2e=${marker}`, {
    data: { login: 'admin', password: 'admin' },
  });
  expect(response.status()).toBe(200);

  const logs = await readLogs(request, marker);
  expect(logs).toHaveLength(1);
  expect(logs[0]).toMatchObject({ code: '200', method: 'POST', request_body: '***', response_body: '***' });
  expect(logs[0].process_time).toBeTruthy();
});
