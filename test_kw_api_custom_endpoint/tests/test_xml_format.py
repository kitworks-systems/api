from lxml import etree

from odoo.tests.common import HttpCase, tagged


@tagged('-at_install', 'post_install')
class TestXmlFormat(HttpCase):

    def setUp(self):
        super().setUp()
        Model = self.env['kw.api.test.compute'].sudo()
        self.record = Model.create({'name': 'xml1', 'base_value': 7})
        self.model = self.env['ir.model'].sudo().search(
            [('model', '=', 'kw.api.test.compute')], limit=1)
        field = self.env['ir.model.fields'].sudo().search(
            [('model', '=', 'kw.api.test.compute'),
             ('name', '=', 'name')], limit=1)
        self.endpoint = self.env['kw.api.custom.endpoint'].sudo().create({
            'name': 'XML endpoint',
            'api_name': 'test_xml',
            'is_paginated': False,
            'is_api_key_required': False,
            'is_token_required': False,  # nosec B105
            'respect_acl': False,
            'is_log_enabled': False,
            'model_id': self.model.id,
            'field_ids': [(0, 0, {'model_field_id': field.id})],
        })
        self.endpoint.kw_http_request_log_source_id.sudo().type = 'xml'

    def test_xml_response(self):
        resp = self.url_open(
            f'/kw_api/custom/test_xml/{self.record.id}')
        self.assertEqual(resp.status_code, 200)
        self.assertIn('application/xml', resp.headers.get('Content-Type'))
        root = etree.fromstring(resp.content)
        self.assertEqual(root.tag, 'response')
        self.assertEqual(root.findtext('content/name'), 'xml1')
        self.assertEqual(root.findtext('code'), '200')

    def test_json_remains_default(self):
        self.endpoint.kw_http_request_log_source_id.sudo().type = 'json'
        resp = self.url_open(
            f'/kw_api/custom/test_xml/{self.record.id}')
        self.assertEqual(resp.status_code, 200)
        self.assertIn('application/json', resp.headers.get('Content-Type'))
        self.assertEqual(resp.json()['content']['name'], 'xml1')
