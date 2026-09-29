import json

from odoo.tests.common import HttpCase, tagged
from odoo.tools import mute_logger


@tagged('-at_install', 'post_install')
class TestErrorSanitization(HttpCase):

    def setUp(self):
        super().setUp()
        self.line_model = self.env['ir.model'].sudo().search(
            [('model', '=', 'kw.api.test.line')], limit=1)
        self.faulty_model = self.env['ir.model'].sudo().search(
            [('model', '=', 'kw.api.test.faulty')], limit=1)

    def _field(self, model, name):
        return self.env['ir.model.fields'].sudo().search(
            [('model', '=', model), ('name', '=', name)], limit=1)

    @mute_logger(
        'odoo.addons.kw_api.core.dispatcher',
        'odoo.sql_db',
        'odoo.http',
    )
    def test_foreign_key_violation_message_is_sanitized(self):
        self.env['kw.api.custom.endpoint'].sudo().create({
            'name': 'FK sanitize', 'api_name': 'err_fk',
            'model_id': self.line_model.id, 'is_log_enabled': False,
            'respect_acl': False,
            'is_token_required': False,  # nosec B105
            'is_api_key_required': False,
            'is_create_enabled': True, 'is_paginated': False,
            'field_ids': [
                (0, 0, {'model_field_id': self._field(
                    'kw.api.test.line', 'name').id}),
                (0, 0, {'model_field_id': self._field(
                    'kw.api.test.line', 'parent_id').id}),
            ],
        })
        resp = self.url_open(
            '/kw_api/custom/err_fk',
            data=json.dumps({'name': 'orphan', 'parent_id': 999999999}),
            headers={'Content-Type': 'application/json'})
        raw = resp.text
        self.assertGreaterEqual(resp.status_code, 400)
        self.assertNotIn('kw_api_test_line', raw)
        self.assertNotIn('kw_api_test_parent', raw)
        self.assertNotIn('constraint', raw.lower())
        self.assertNotIn('DETAIL', raw)
        body = resp.json()
        if resp.status_code == 400 and 'error' in body \
                and body['error'].get('code') == 'data_error':
            self.assertEqual(
                body['error']['message'], 'Data integrity error')

    @mute_logger(
        'odoo.addons.kw_api.core.dispatcher',
        'odoo.http',
    )
    def test_unexpected_exception_message_is_sanitized(self):
        self.env['kw.api.custom.endpoint'].sudo().create({
            'name': 'Generic sanitize', 'api_name': 'err_generic',
            'model_id': self.faulty_model.id, 'is_log_enabled': False,
            'respect_acl': False,
            'is_token_required': False,  # nosec B105
            'is_api_key_required': False,
            'is_create_enabled': True, 'is_paginated': False,
            'field_ids': [
                (0, 0, {'model_field_id': self._field(
                    'kw.api.test.faulty', 'name').id}),
                (0, 0, {'model_field_id': self._field(
                    'kw.api.test.faulty', 'boom').id}),
            ],
        })
        resp = self.url_open(
            '/kw_api/custom/err_generic',
            data=json.dumps({'name': 'x', 'boom': True}),
            headers={'Content-Type': 'application/json'})
        self.assertEqual(resp.status_code, 400)
        body = resp.json()
        self.assertEqual(body['error']['code'], 'data_error')
        self.assertEqual(
            body['error']['message'], 'Unexpected error while saving data')
        self.assertNotIn('secret_table', json.dumps(body))
        self.assertNotIn('secret_column', json.dumps(body))
