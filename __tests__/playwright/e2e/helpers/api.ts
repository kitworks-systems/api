import { test as base, expect, type APIRequestContext } from '@playwright/test';
import { callKw, unique } from './rpc';

export const CATEGORY_MODEL = 'kw.api.test.category';

export type TokenPayload = {
  name: string;
  refresh_token: string;
  user_id: number;
  is_expired: boolean;
  is_refresh_token_expired: boolean;
};

export type Endpoint = { id: number; apiName: string; url: string };

type ApiFixtures = {
  api: APIRequestContext;
  createEndpoint: (values?: Record<string, unknown>) => Promise<Endpoint>;
};

export const test = base.extend<ApiFixtures>({
  api: async ({ playwright, baseURL }, use) => {
    const api = await playwright.request.newContext({
      baseURL,
      storageState: { cookies: [], origins: [] },
    });
    if (process.env.ODOO_DB) {
      await api.get(`/web/login?db=${process.env.ODOO_DB}`);
    }
    await use(api);
    await api.dispose();
  },
  createEndpoint: async ({ request }, use) => {
    const created: number[] = [];
    await use(async (values = {}) => {
      const [modelId] = await callKw<number[]>(request, 'ir.model', 'search', [
        [['model', '=', CATEGORY_MODEL]],
      ]);
      const modelFields = await callKw<{ id: number }[]>(request, 'ir.model.fields', 'search_read', [
        [['model', '=', CATEGORY_MODEL], ['name', 'in', ['name', 'code']]],
        ['name'],
      ]);
      expect(modelFields).toHaveLength(2);
      const apiName = unique('e2e_category');
      const id = await callKw<number>(request, 'kw.api.custom.endpoint', 'create', [
        {
          name: apiName,
          api_name: apiName,
          model_id: modelId,
          field_ids: modelFields.map((field) => [0, 0, { model_field_id: field.id, is_searchable: true }]),
          ...values,
        },
      ]);
      created.push(id);
      return { id, apiName, url: `/kw_api/custom/${apiName}` };
    });
    if (created.length) {
      await callKw(request, 'kw.api.custom.endpoint', 'unlink', [created]);
    }
  },
});

export function bearer(credential: string): Record<string, string> {
  return { Authorization: `Bearer ${credential}` };
}

export async function issueToken(api: APIRequestContext): Promise<TokenPayload> {
  const response = await api.post('/kw_api/auth/token', {
    data: { login: 'admin', password: 'admin' },
  });
  expect(response.status()).toBe(200);
  return (await response.json()) as TokenPayload;
}
