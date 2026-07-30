from odoo.exceptions import ValidationError
from odoo.tests.common import HttpCase, tagged
from odoo.tools import mute_logger


@tagged('-at_install', 'post_install')
class TestRoutePath(HttpCase):

    def setUp(self):
        super().setUp()
        self.model = self.env['ir.model'].sudo().search(
            [('model', '=', 'kw.api.test.compute')], limit=1)
        self.record = self.env['kw.api.test.compute'].sudo().create({
            'name': 'routed1', 'base_value': 1})

    def _make_endpoint(self, api_name, route_path):
        return self.env['kw.api.custom.endpoint'].sudo().create({
            'name': 'Routed endpoint %s' % api_name,
            'api_name': api_name,
            'is_paginated': False,
            'is_api_key_required': False,
            'is_token_required': False,  # nosec B105
            'is_log_enabled': False,
            'model_id': self.model.id,
            'respect_acl': False,
            'route_path': route_path,
        })

    @mute_logger(
        'odoo.addons.kw_api.core.dispatcher',
        'odoo.http',
        'odoo.addons.base.models.ir_model',
    )
    def test_route_path_served_without_restart(self):
        resp = self.url_open('/api/v1/things')
        self.assertEqual(resp.status_code, 404,
                         'path must not exist before endpoint creation')
        self._make_endpoint('test_routed', '/api/v1/things')
        resp = self.url_open('/api/v1/things')
        self.assertEqual(resp.status_code, 200)
        resp = self.url_open(f'/api/v1/things/{self.record.id}')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()['content']['id'], self.record.id)

    @mute_logger(
        'odoo.addons.kw_api.core.dispatcher',
        'odoo.http',
        'odoo.addons.base.models.ir_model',
    )
    def test_route_path_removed_on_unlink(self):
        endpoint = self._make_endpoint('test_routed_rm', '/api/v1/gone')
        resp = self.url_open('/api/v1/gone')
        self.assertEqual(resp.status_code, 200)
        endpoint.unlink()
        resp = self.url_open('/api/v1/gone')
        self.assertEqual(resp.status_code, 404)

    @mute_logger(
        'odoo.addons.kw_api.core.dispatcher',
        'odoo.http',
        'odoo.addons.base.models.ir_model',
    )
    def test_route_path_deactivated(self):
        endpoint = self._make_endpoint('test_routed_off', '/api/v1/off')
        self.assertEqual(self.url_open('/api/v1/off').status_code, 200)
        endpoint.active = False
        self.assertEqual(self.url_open('/api/v1/off').status_code, 404)

    def test_route_path_validation(self):
        with self.assertRaises(ValidationError):
            self._make_endpoint('test_bad1', 'no-slash')
        with self.assertRaises(ValidationError):
            self._make_endpoint('test_bad2', '/web/hack')
        with self.assertRaises(ValidationError):
            self._make_endpoint('test_bad3', '/kw_api/custom/x')

    def test_default_route_still_works(self):
        self._make_endpoint('test_routed_both', '/api/v1/both')
        resp = self.url_open('/kw_api/custom/test_routed_both')
        self.assertEqual(resp.status_code, 200)

    def test_route_path_rejects_dynamic_converters(self):
        with self.assertRaises(ValidationError):
            self._make_endpoint('test_conv1', '/api/<foo:x>')
        with self.assertRaises(ValidationError):
            self._make_endpoint('test_conv2', '/api/<string:obj_id>')

    def test_route_path_rejects_all_forbidden_prefixes(self):
        prefixes = (
            '/web', '/odoo', '/kw_api', '/website', '/my', '/mail',
            '/payment', '/report', '/jsonrpc', '/xmlrpc', '/websocket',
            '/longpolling', '/static')
        for i, prefix in enumerate(prefixes):
            with self.assertRaises(ValidationError, msg=prefix):
                self._make_endpoint(
                    'test_prefix_%s' % i, prefix + '/x')

    def test_route_path_accepts_valid_path(self):
        endpoint = self._make_endpoint('test_valid_orders', '/api/orders')
        self.assertEqual(endpoint.route_path, '/api/orders')

    @mute_logger(
        'odoo.addons.kw_api.core.dispatcher',
        'odoo.http',
        'odoo.addons.base.models.ir_model',
    )
    def test_invalid_db_route_path_skipped_without_breaking_others(self):
        good = self._make_endpoint('test_routed_good', '/api/v1/good')
        bad = self._make_endpoint(
            'test_routed_bad_seed', '/api/v1/seed_bad')
        self.env.cr.execute(
            "UPDATE kw_api_custom_endpoint SET route_path = %s "
            "WHERE id = %s", ('/api/<broken:x>', bad.id))
        rules = list(
            self.env['ir.http'].sudo()._kw_api_custom_path_rules())
        urls = {u for u, dummy in rules}
        self.assertIn('/api/v1/good', urls)
        self.assertNotIn('/api/<broken:x>', urls)
        good._kw_api_invalidate_routing()
        resp = self.url_open('/api/v1/good')
        self.assertEqual(resp.status_code, 200)
        resp = self.url_open('/api/v1/seed_bad')
        self.assertEqual(resp.status_code, 404)
