import base64
import json
from unittest import mock

from odoo.tests.common import HttpCase, tagged


@tagged('-at_install', 'post_install')
class TestBinaryInbound(HttpCase):

    def setUp(self):
        super().setUp()
        self.env['ir.config_parameter'].sudo().set_str(
            'web.base.url', self.base_url())
        self.Binary = self.env['kw.api.test.binary'].sudo()
        self.Category = self.env['kw.api.test.category'].sudo()
        self.Endpoint = self.env['kw.api.custom.endpoint'].sudo()

    def _field(self, model, name):
        return self.env['ir.model.fields'].sudo().search(
            [('model', '=', model), ('name', '=', name)], limit=1)

    def _model(self, model):
        return self.env['ir.model'].sudo().search(
            [('model', '=', model)], limit=1)

    def _make_endpoint(self, api_name, model, fields_spec, **extra):
        field_ids = []
        for spec in fields_spec:
            spec = dict(spec)
            fname = spec.pop('field')
            spec['model_field_id'] = self._field(model, fname).id
            field_ids.append((0, 0, spec))
        vals = {
            'name': api_name, 'api_name': api_name,
            'model_id': self._model(model).id,
            'kind': 'fields', 'respect_acl': False,
            'is_token_required': False,  # nosec B105
            'is_api_key_required': False, 'is_log_enabled': False,
            'is_create_enabled': True, 'is_update_enabled': True,
            'is_paginated': False, 'field_ids': field_ids}
        vals.update(extra)
        return self.Endpoint.create(vals)

    def _make_binary_endpoint(self, api_name, with_category=False):
        fields_spec = [{'field': 'name'}, {'field': 'file_data'}]
        if with_category:
            fields_spec.append({'field': 'category_id'})
        return self._make_endpoint(
            api_name, 'kw.api.test.binary', fields_spec)

    def _post(self, api_name, payload, obj_id=None):
        url = '/kw_api/custom/%s' % api_name
        if obj_id:
            url = '%s/%s' % (url, obj_id)
        return self.url_open(
            url, data=json.dumps(payload),
            headers={'Content-Type': 'application/json'})

    def test_data_uri_base64_decoded_on_create(self):
        self._make_binary_endpoint('bin_create')
        content = b'hello world'
        payload_b64 = base64.b64encode(content).decode()
        resp = self._post('bin_create', {
            'name': 'F1',
            'file_data': 'data:text/plain;base64,%s' % payload_b64})
        self.assertEqual(resp.status_code, 200)
        rec = self.Binary.browse(resp.json()['content']['id'])
        self.assertEqual(rec.file_data.to_base64(), payload_b64)

    def test_data_uri_base64_decoded_on_update(self):
        self._make_binary_endpoint('bin_update')
        rec = self.Binary.create({'name': 'F2'})
        content = b'updated content'
        payload_b64 = base64.b64encode(content).decode()
        resp = self._post(
            'bin_update',
            {'file_data': 'data:application/octet-stream;base64,%s'
                          % payload_b64},
            obj_id=rec.id)
        self.assertEqual(resp.status_code, 200)
        rec.invalidate_recordset()
        self.assertEqual(rec.file_data.to_base64(), payload_b64)

    def test_data_uri_metadata_variants_decoded(self):
        self._make_binary_endpoint('bin_meta')
        content = b'meta variant'
        payload_b64 = base64.b64encode(content).decode()
        variants = [
            'data:;base64,%s' % payload_b64,
            'data:img/png;charset=utf-8;base64,%s' % payload_b64,
        ]
        for i, uri in enumerate(variants):
            with self.subTest(uri=uri):
                resp = self._post('bin_meta', {
                    'name': 'M%s' % i, 'file_data': uri})
                self.assertEqual(resp.status_code, 200)
                rec = self.Binary.browse(resp.json()['content']['id'])
                self.assertEqual(rec.file_data.to_base64(), payload_b64)

    def test_data_uri_without_base64_marker_left_untouched(self):
        # the value is passed to write() untouched; since 20.0 binary
        # fields only accept base64 strings, so write() rejects it
        self._make_binary_endpoint('bin_plain_uri')
        raw = 'data:text/plain,not-base64-content'
        resp = self._post('bin_plain_uri', {'name': 'P1', 'file_data': raw})
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json()['error']['code'], 'data_error')
        self.assertFalse(self.Binary.search([('name', '=', 'P1')]))

    def test_http_url_rejected_without_network_call(self):
        self._make_binary_endpoint('bin_http')
        for scheme_url in (
                'http://example.com/f.png', 'https://example.com/f.png'):
            with self.subTest(url=scheme_url):
                with mock.patch('requests.get') as mock_get, \
                        mock.patch('requests.post') as mock_post, \
                        mock.patch(
                            'urllib.request.urlopen') as mock_urlopen:
                    resp = self._post('bin_http', {
                        'name': 'H', 'file_data': scheme_url})
                    self.assertEqual(resp.status_code, 422)
                    self.assertEqual(
                        resp.json()['error']['code'], 'validation_error')
                    mock_get.assert_not_called()
                    mock_post.assert_not_called()
                    mock_urlopen.assert_not_called()
        self.assertFalse(self.Binary.search([('name', '=', 'H')]))

    def test_plain_base64_string_left_untouched(self):
        self._make_binary_endpoint('bin_plain_b64')
        plain = base64.b64encode(b'legacy content').decode()
        resp = self._post('bin_plain_b64', {
            'name': 'PB', 'file_data': plain})
        self.assertEqual(resp.status_code, 200)
        rec = self.Binary.browse(resp.json()['content']['id'])
        self.assertEqual(rec.file_data.to_base64(), plain)

    def test_false_and_none_values_left_untouched(self):
        self._make_binary_endpoint('bin_falsy')
        resp = self._post('bin_falsy', {
            'name': 'FALSY', 'file_data': False})
        self.assertEqual(resp.status_code, 200)
        rec = self.Binary.browse(resp.json()['content']['id'])
        self.assertFalse(rec.file_data)
        resp = self._post('bin_falsy', {
            'name': 'NONE', 'file_data': None})
        self.assertEqual(resp.status_code, 200)
        rec = self.Binary.browse(resp.json()['content']['id'])
        self.assertFalse(rec.file_data)

    def test_binary_field_alongside_relation_field(self):
        self._make_binary_endpoint('bin_with_rel', with_category=True)
        cat = self.Category.create({'name': 'Cat1'})
        content = b'combo content'
        payload_b64 = base64.b64encode(content).decode()
        resp = self._post('bin_with_rel', {
            'name': 'Combo',
            'file_data': 'data:application/pdf;base64,%s' % payload_b64,
            'category_id': cat.id})
        self.assertEqual(resp.status_code, 200)
        rec = self.Binary.browse(resp.json()['content']['id'])
        self.assertEqual(rec.file_data.to_base64(), payload_b64)
        self.assertEqual(rec.category_id, cat)
