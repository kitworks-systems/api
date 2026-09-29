from odoo.tests.common import HttpCase, tagged
from odoo.tools import mute_logger


@tagged('-at_install', 'post_install')
class TestEndpointCors(HttpCase):

    def setUp(self):
        super().setUp()
        self.model = self.env['ir.model'].sudo().search(
            [('model', '=', 'kw.api.test.compute')], limit=1)
        self.endpoint = self.env['kw.api.custom.endpoint'].sudo().create({
            'name': 'CORS endpoint',
            'api_name': 'test_cors',
            'is_paginated': False,
            'is_api_key_required': False,
            'is_token_required': True,  # nosec B105
            'is_cors_required': True,
            'is_log_enabled': False,
            'model_id': self.model.id,
        })

    def _options(self, url):
        return self.opener.options(self.base_url() + url, timeout=20)

    def test_options_preflight_204(self):
        resp = self._options('/kw_api/custom/test_cors')
        self.assertEqual(resp.status_code, 204)
        self.assertEqual(
            resp.headers.get('Access-Control-Allow-Origin'), '*')
        self.assertIn(
            'DELETE', resp.headers.get('Access-Control-Allow-Methods', ''))
        self.assertIn(
            'authorization',
            resp.headers.get('Access-Control-Allow-Headers', ''))

    def test_options_without_cors_405(self):
        self.endpoint.sudo().is_cors_required = False
        resp = self._options('/kw_api/custom/test_cors')
        self.assertEqual(resp.status_code, 405)

    @mute_logger(
        'odoo.addons.kw_api.core.dispatcher',
        'odoo.http',
        'odoo.addons.base.models.ir_model',
    )
    def test_error_response_has_cors_headers(self):
        resp = self.url_open('/kw_api/custom/test_cors')
        self.assertEqual(resp.status_code, 401)
        self.assertEqual(
            resp.headers.get('Access-Control-Allow-Origin'), '*')

    def test_success_response_has_cors_headers(self):
        self.endpoint.sudo().write({
            'is_token_required': False, 'respect_acl': False})  # nosec B105
        resp = self.url_open('/kw_api/custom/test_cors')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(
            resp.headers.get('Access-Control-Allow-Origin'), '*')

    def test_non_cors_endpoint_has_no_cors_headers(self):
        self.endpoint.sudo().write({
            'is_cors_required': False,
            'is_token_required': False,  # nosec B105
            'respect_acl': False})
        resp = self.url_open('/kw_api/custom/test_cors')
        self.assertEqual(resp.status_code, 200)
        self.assertIsNone(resp.headers.get('Access-Control-Allow-Origin'))

    @mute_logger(
        'odoo.addons.kw_api.core.dispatcher',
        'odoo.http',
        'odoo.addons.base.models.ir_model',
    )
    def test_malformed_body_has_cors_headers(self):
        self.endpoint.sudo().write({
            'is_token_required': False,  # nosec B105
            'respect_acl': False,
            'is_create_enabled': True,
        })
        resp = self.url_open(
            '/kw_api/custom/test_cors',
            data=b'{not json',
            headers={'Content-Type': 'application/json'},
        )
        self.assertGreaterEqual(resp.status_code, 400)
        self.assertEqual(
            resp.headers.get('Access-Control-Allow-Origin'), '*')

    @mute_logger(
        'odoo.addons.kw_api.core.dispatcher',
        'odoo.http',
        'odoo.addons.base.models.ir_model',
    )
    def test_unknown_endpoint_has_cors_headers(self):
        resp = self.url_open('/kw_api/custom/no_such_cors_ep')
        self.assertEqual(resp.status_code, 404)
        self.assertEqual(
            resp.headers.get('Access-Control-Allow-Origin'), '*')

    @mute_logger(
        'odoo.addons.kw_api.core.dispatcher',
        'odoo.http',
        'odoo.addons.base.models.ir_model',
    )
    def test_malformed_body_non_cors_has_no_headers(self):
        self.endpoint.sudo().write({
            'is_cors_required': False,
            'is_token_required': False,  # nosec B105
            'respect_acl': False,
            'is_create_enabled': True,
        })
        resp = self.url_open(
            '/kw_api/custom/test_cors',
            data=b'{not json',
            headers={'Content-Type': 'application/json'},
        )
        self.assertGreaterEqual(resp.status_code, 400)
        self.assertIsNone(resp.headers.get('Access-Control-Allow-Origin'))
