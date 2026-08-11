import json

from odoo.tests.common import HttpCase, tagged


@tagged('-at_install', 'post_install')
class TestRequiredParams(HttpCase):
    """``kw.api.custom.endpoint.field.is_required`` marks a field as a
    mandatory request parameter, enforced by
    ``_kw_assert_required_params()`` at each of its three call sites:
    ``response()`` (GET), ``delete()`` (DELETE) and ``change()`` (POST).
    A missing required param must raise a clean ``KwApiError`` (400);
    a present one must let the request through.
    """

    def setUp(self):
        super().setUp()
        self.env['ir.config_parameter'].sudo().set_param(
            'web.base.url', self.base_url())
        self.Parent = self.env['kw.api.test.parent'].sudo()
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

    def _get(self, path):
        return self.url_open('/kw_api/custom/%s' % path)

    def _post(self, path, payload):
        return self.url_open(
            '/kw_api/custom/%s' % path, data=json.dumps(payload),
            headers={'Content-Type': 'application/json'})

    def _delete(self, path):
        url = self.base_url() + '/kw_api/custom/%s' % path
        return self.opener.delete(url, timeout=12)

    # -- response() ----------------------------------------------------

    def test_response_missing_required_param_rejected(self):
        self._make_endpoint('req_resp', 'kw.api.test.parent', [
            {'field': 'name'},
            {'field': 'ref', 'is_required': True}])
        resp = self._get('req_resp')
        self.assertEqual(resp.status_code, 400, resp.text)
        self.assertIn('ref', resp.json()['error']['message'])

    def test_response_with_required_param_succeeds(self):
        self.Parent.create({'name': 'P1', 'ref': 'r1'})
        self._make_endpoint('req_resp_ok', 'kw.api.test.parent', [
            {'field': 'name'},
            {'field': 'ref', 'is_required': True}])
        resp = self._get('req_resp_ok?ref=r1')
        self.assertEqual(resp.status_code, 200, resp.text)

    # -- delete() --------------------------------------------------------

    def test_delete_missing_required_param_rejected(self):
        parent = self.Parent.create({'name': 'P2', 'ref': 'r2'})
        self._make_endpoint('req_del', 'kw.api.test.parent', [
            {'field': 'name'},
            {'field': 'ref', 'is_required': True}],
            is_delete_enabled=True)
        resp = self._delete('req_del/%s' % parent.id)
        self.assertEqual(resp.status_code, 400, resp.text)
        self.assertIn('ref', resp.json()['error']['message'])
        self.assertTrue(parent.exists())

    def test_delete_with_required_param_succeeds(self):
        parent = self.Parent.create({'name': 'P3', 'ref': 'r3'})
        self._make_endpoint('req_del_ok', 'kw.api.test.parent', [
            {'field': 'name'},
            {'field': 'ref', 'is_required': True}],
            is_delete_enabled=True)
        resp = self._delete('req_del_ok/%s?ref=r3' % parent.id)
        self.assertEqual(resp.status_code, 200, resp.text)
        self.assertFalse(parent.exists())

    # -- change() --------------------------------------------------------

    def test_change_missing_required_param_rejected(self):
        self._make_endpoint('req_change', 'kw.api.test.parent', [
            {'field': 'name'},
            {'field': 'ref', 'is_required': True}])
        resp = self._post('req_change', {'name': 'P4'})
        self.assertEqual(resp.status_code, 400, resp.text)
        self.assertIn('ref', resp.json()['error']['message'])
        self.assertFalse(self.Parent.search([('name', '=', 'P4')]))

    def test_change_with_required_param_succeeds(self):
        self._make_endpoint('req_change_ok', 'kw.api.test.parent', [
            {'field': 'name'},
            {'field': 'ref', 'is_required': True}])
        resp = self._post('req_change_ok?ref=r5', {'name': 'P5'})
        self.assertEqual(resp.status_code, 200, resp.text)
        self.assertTrue(self.Parent.search([('name', '=', 'P5')]))
