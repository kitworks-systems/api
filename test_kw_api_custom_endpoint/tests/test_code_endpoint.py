import json

from odoo.tests.common import HttpCase, tagged


@tagged('-at_install', 'post_install')
class TestCodeEndpoint(HttpCase):

    def setUp(self):
        super().setUp()
        self.model = self.env['ir.model'].sudo().search(
            [('model', '=', 'kw.api.test.compute')], limit=1)
        self.endpoint = self.env['kw.api.custom.endpoint'].sudo().create({
            'name': 'Code endpoint',
            'api_name': 'test_code',
            'kind': 'code',
            'is_paginated': False,
            'is_api_key_required': False,
            'is_token_required': False,  # nosec B105
            'is_log_enabled': False,
            'is_create_enabled': True,
            'model_id': self.model.id,
            'respect_acl': False,
            'code_snippet': (
                "result = {'payload': {"
                "'answer': (data or {}).get('x', 0) + 1, "
                "'method': request_method}}"),
        })

    def test_code_get(self):
        resp = self.url_open('/kw_api/custom/test_code')
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual(body['answer'], 1)
        self.assertEqual(body['method'], 'GET')

    def test_code_post(self):
        resp = self.url_open(
            '/kw_api/custom/test_code',
            data=json.dumps({'x': 41}),
            headers={'Content-Type': 'application/json'})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()['answer'], 42)

    def test_code_custom_status(self):
        self.endpoint.sudo().code_snippet = (
            "result = {'payload': {'ok': True}, 'status_code': 201}")
        resp = self.url_open('/kw_api/custom/test_code')
        self.assertEqual(resp.status_code, 201)

    def test_code_snippet_error_400(self):
        self.endpoint.sudo().code_snippet = 'result = 1 / 0'
        resp = self.url_open('/kw_api/custom/test_code')
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json()['error']['code'], 'endpoint_error')

    def test_code_empty_snippet_400(self):
        self.endpoint.sudo().code_snippet = False
        resp = self.url_open('/kw_api/custom/test_code')
        self.assertEqual(resp.status_code, 400)

    def test_code_kw_api_error_passthrough(self):
        self.endpoint.sudo().code_snippet = (
            "raise KwApiError('teapot', 'I am a teapot', http_status=418)")
        resp = self.url_open('/kw_api/custom/test_code')
        self.assertEqual(resp.status_code, 418)
        self.assertEqual(resp.json()['error']['code'], 'teapot')
