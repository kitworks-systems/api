import { randomUUID } from 'node:crypto';
import { expect, type APIRequestContext } from '@playwright/test';

export function unique(prefix: string): string {
  return `${prefix}_${randomUUID().replace(/-/g, '').slice(0, 12)}`;
}

export async function callKw<T>(
  request: APIRequestContext,
  model: string,
  method: string,
  args: unknown[] = [],
  kwargs: Record<string, unknown> = {},
): Promise<T> {
  const response = await request.post(`/web/dataset/call_kw/${model}/${method}`, {
    data: { jsonrpc: '2.0', method: 'call', params: { model, method, args, kwargs } },
  });
  const body = await response.json();
  expect(body.error, body.error?.data?.message).toBeUndefined();
  return body.result as T;
}
