"""
Tests for kw_api_custom_endpoint compute field handling.

Reproduces user-reported issue: compute fields return 0 instead of value.
"""

import json
import logging

from odoo.tests.common import HttpCase, tagged

_logger = logging.getLogger(__name__)


def _expect(rec):
    return {
        'computed_int': (rec.base_value or 0) * 10 + 7,
        'computed_float': (rec.base_value or 0) * 1.5 + 0.25,
        'computed_char': f'computed-{rec.base_value or 0}',
        'stored_int': (rec.base_value or 0) * 100 + 1,
        'computed_monetary': (rec.base_value or 0) * 12.5 + 3.75,
    }


@tagged('-at_install', 'post_install')
class TestComputeFieldEndpoint(HttpCase):

    def setUp(self):
        super().setUp()
        self.env['ir.config_parameter'].sudo().set_param(
            'kw_api.kw_api_is_log_enabled', '0'
        )
        self.env['ir.config_parameter'].sudo().set_param(
            'web.base.url', self.base_url()
        )
        self.partner = self.env['res.partner'].sudo().create({
            'name': 'Compute Partner',
        })
        Model = self.env['kw.api.test.compute'].sudo()
        self.records = Model.create([
            {'name': 'r1', 'base_value': 5, 'partner_id': self.partner.id},
            {'name': 'r2', 'base_value': 0, 'partner_id': self.partner.id},
            {'name': 'r3', 'base_value': 12, 'partner_id': False},
        ])
        self.model = self.env['ir.model'].sudo().search(
            [('model', '=', 'kw.api.test.compute')], limit=1)
        self.field_records = {
            f.name: f for f in self.env['ir.model.fields'].sudo().search(
                [('model', '=', 'kw.api.test.compute')])
        }
        self.endpoint = self._make_endpoint(
            api_name='test_compute',
            is_paginated=False,
        )
        self.endpoint_paginated = self._make_endpoint(
            api_name='test_compute_pag',
            is_paginated=True,
        )

    def _make_endpoint(self, api_name, is_paginated):
        names = [
            'name', 'base_value', 'computed_int', 'computed_float',
            'computed_char', 'stored_int', 'computed_monetary',
            'computed_from_partner',
        ]
        return self.env['kw.api.custom.endpoint'].sudo().create({
            'name': f'Endpoint {api_name}',
            'api_name': api_name,
            'kind': 'fields',
            'is_paginated': is_paginated,
            'is_api_key_required': False,
            'is_token_required': False,  # nosec B105
            'is_list_enabled': True,
            'is_get_enabled': True,
            'is_log_enabled': False,
            'respect_acl': False,
            'model_id': self.model.id,
            'field_ids': [
                (0, 0, {'model_field_id': self.field_records[n].id})
                for n in names
            ],
        })

    def test_get_single_record_compute_values(self):
        rec = self.records[0]
        url = f'/kw_api/custom/test_compute/{rec.id}'
        response = self.url_open(url)
        self.assertEqual(response.status_code, 200)
        body = response.json()
        _logger.info('SINGLE GET: %s', json.dumps(body, default=str))
        content = body.get('content', {})
        expect = _expect(rec)
        self.assertEqual(content.get('base_value'), 5)
        self.assertEqual(content.get('stored_int'), expect['stored_int'])
        self.assertEqual(content.get('computed_int'), expect['computed_int'])
        self.assertAlmostEqual(
            content.get('computed_float'), expect['computed_float'], places=2)
        self.assertEqual(
            content.get('computed_char'), expect['computed_char'])
        self.assertAlmostEqual(
            content.get('computed_monetary'),
            expect['computed_monetary'], places=2)
        self.assertEqual(
            content.get('computed_from_partner'), self.partner.name)

    def test_list_unpaginated_compute_values(self):
        url = '/kw_api/custom/test_compute'
        response = self.url_open(url)
        self.assertEqual(response.status_code, 200)
        body = response.json()
        _logger.info('LIST UNPAG: %s', json.dumps(body, default=str))
        content = body.get('content')
        self.assertIsInstance(content, list, 'expected list of records')
        ids_seen = {x.get('id') for x in content}
        self.assertTrue(set(self.records.ids).issubset(ids_seen))
        for rec in self.records:
            row = next(x for x in content if x.get('id') == rec.id)
            expect = _expect(rec)
            self.assertEqual(row['base_value'], rec.base_value, msg=rec.name)
            self.assertEqual(
                row['computed_int'], expect['computed_int'], msg=rec.name)
            self.assertEqual(
                row['stored_int'], expect['stored_int'], msg=rec.name)
            self.assertAlmostEqual(
                row['computed_float'], expect['computed_float'], places=2,
                msg=rec.name)
            self.assertEqual(
                row['computed_char'], expect['computed_char'], msg=rec.name)
            self.assertAlmostEqual(
                row['computed_monetary'], expect['computed_monetary'],
                places=2, msg=rec.name)

    def test_list_paginated_compute_values(self):
        url = '/kw_api/custom/test_compute_pag'
        response = self.url_open(url)
        self.assertEqual(response.status_code, 200)
        body = response.json()
        _logger.info('LIST PAG: %s', json.dumps(body, default=str))
        content = body.get('content')
        self.assertIsInstance(content, list, 'paginated content must be list')
        self.assertGreaterEqual(body.get('totalElements', 0), 3)
        for rec in self.records:
            row = next(
                (x for x in content if x.get('id') == rec.id), None)
            if row is None:
                continue
            expect = _expect(rec)
            self.assertEqual(
                row['computed_int'], expect['computed_int'], msg=rec.name)
            self.assertEqual(
                row['stored_int'], expect['stored_int'], msg=rec.name)
            self.assertAlmostEqual(
                row['computed_monetary'], expect['computed_monetary'],
                places=2, msg=rec.name)
