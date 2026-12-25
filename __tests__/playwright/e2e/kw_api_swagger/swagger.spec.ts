import { expect } from '@playwright/test';
import { test } from '../helpers/api';
import { collectJsErrors } from '../helpers/actions';

test('swagger.json describes only the enabled operations of an endpoint', async ({ request, createEndpoint }) => {
  const readOnly = await createEndpoint();
  const writable = await createEndpoint({ is_create_enabled: true });

  const response = await request.get('/kw_api/swagger/swagger.json');
  expect(response.status()).toBe(200);
  expect(response.headers()['content-type']).toContain('application/json');
  const spec = await response.json();

  expect(spec.openapi).toBe('3.0.0');
  expect(Object.keys(spec.paths[readOnly.url])).toEqual(['get']);
  expect(Object.keys(spec.paths[`${readOnly.url}/{id}`])).toEqual(['get']);
  expect(Object.keys(spec.paths[writable.url]).sort()).toEqual(['get', 'post']);
  expect(spec.paths[writable.url].post.requestBody.content['application/json'].schema.properties).toHaveProperty(
    'code',
  );
});

test('the Swagger page renders the endpoint for admin', async ({ page, createEndpoint }) => {
  const endpoint = await createEndpoint();
  const jsErrors = collectJsErrors(page);

  await page.goto('/kw_api/swagger/');

  await expect(page).toHaveTitle('Swagger API Documentation');
  await expect(page.locator('.swagger-ui .info .title')).toContainText('Swagger API documentation');
  await expect(page.locator(`.opblock-summary-path[data-path="${endpoint.url}"]`)).toBeVisible();
  expect(jsErrors).toEqual([]);
});

test('an anonymous visitor gets no specification', async ({ api }) => {
  const response = await api.get('/kw_api/swagger/swagger.json', { maxRedirects: 0 });

  expect(response.status()).toBe(303);
  expect(response.headers()['location']).toContain('/web/login');
});
