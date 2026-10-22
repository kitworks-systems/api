import json

from odoo.tests import tagged
from odoo.tests.common import HttpCase


@tagged('post_install', '-at_install')
class TestContractSchema(HttpCase):
    """Declarative OpenAPI contract generated from endpoint config."""

    def setUp(self):
        super().setUp()
        self.web_base_url = self.env['ir.config_parameter'].sudo().get_str(
            'web.base.url')
        self.partner_model = self.env['ir.model'].sudo().search(
            [('model', '=', 'res.partner')], limit=1)
        self.partner_name = self.env['ir.model.fields'].sudo().search(
            [('model', '=', 'res.partner'), ('name', '=', 'name')], limit=1)
        self.partner_type = self.env['ir.model.fields'].sudo().search(
            [('model', '=', 'res.partner'), ('name', '=', 'type')], limit=1)
        self.commercial = self.env['ir.model.fields'].sudo().search(
            [('model', '=', 'res.partner'),
             ('name', '=', 'commercial_partner_id')], limit=1)
        self.authenticate('admin', 'admin')

    def _spec(self):
        resp = self.url_open(
            '%s/kw_api/swagger/swagger.json' % self.web_base_url)
        return json.loads(resp.content.decode('utf-8'))

    def _make(self, vals):
        base = {
            'name': 'C', 'model_id': self.partner_model.id,
            'is_log_enabled': False, 'is_api_key_required': False,
            'is_token_required': False}  # nosec B105
        base.update(vals)
        return self.env['kw.api.custom.endpoint'].sudo().create(base)

    def test_request_schema_drives_request_body(self):
        schema = {'type': 'object', 'required': ['name'],
                  'properties': {'name': {'type': 'string'}}}
        self._make({'api_name': 'c_reqschema', 'is_create_enabled': True,
                    'request_schema': json.dumps(schema)})
        spec = self._spec()
        body = spec['paths']['/kw_api/custom/c_reqschema']['post'][
            'requestBody']['content']['application/json']['schema']
        self.assertEqual(body, schema)

    def test_selection_enum_in_output(self):
        self._make({'api_name': 'c_enum', 'field_ids': [
            (0, 0, {'model_field_id': self.partner_type.id})]})
        spec = self._spec()
        props = spec['paths']['/kw_api/custom/c_enum']['get']['responses'][
            '200']['content']['application/json']['schema']['properties']
        type_schema = props['content']['items']['properties']['type']
        self.assertIn('enum', type_schema)
        self.assertIn('contact', type_schema['enum'])

    def test_pagination_envelope_documented(self):
        self._make({'api_name': 'c_page', 'is_paginated': True,
                    'field_ids': [(0, 0, {
                        'model_field_id': self.partner_name.id})]})
        spec = self._spec()
        schema = spec['paths']['/kw_api/custom/c_page']['get']['responses'][
            '200']['content']['application/json']['schema']
        self.assertEqual(set(schema['properties']) >= {
            'content', 'totalElements', 'totalPages', 'numberOfElements',
            'number', 'last'}, True)
        self.assertEqual(schema['properties']['content']['type'], 'array')

    def test_relation_nesting_via_data_endpoint(self):
        ref = self._make({'api_name': 'c_ref', 'field_ids': [
            (0, 0, {'model_field_id': self.partner_name.id})]})
        self._make({'api_name': 'c_main', 'field_ids': [
            (0, 0, {'model_field_id': self.commercial.id,
                    'relation_display': 'data_endpoint',
                    'data_endpoint_id': ref.id})]})
        spec = self._spec()
        props = spec['paths']['/kw_api/custom/c_main']['get']['responses'][
            '200']['content']['application/json']['schema'][
            'properties']['content']['items']['properties']
        nested = props['commercial_partner_id']
        self.assertEqual(nested['type'], 'object')
        self.assertIn('name', nested['properties'])

    def test_no_endpoint_execution_without_data(self):
        # endpoint on an empty/abstract-ish target still yields a schema
        self._make({'api_name': 'c_nodata', 'field_ids': [
            (0, 0, {'model_field_id': self.partner_name.id})]})
        spec = self._spec()
        op = spec['paths']['/kw_api/custom/c_nodata']['get']
        self.assertIn('200', op['responses'])
        self.assertIn('content', op['responses']['200'])

    def test_error_responses_present(self):
        self._make({'api_name': 'c_err',  # nosec B105
                    'is_token_required': True,
                    'is_create_enabled': True,
                    'request_schema': '{"type": "object"}'})
        spec = self._spec()
        post = spec['paths']['/kw_api/custom/c_err']['post']['responses']
        self.assertIn('400', post)
        self.assertIn('401', post)
        self.assertIn('422', post)
