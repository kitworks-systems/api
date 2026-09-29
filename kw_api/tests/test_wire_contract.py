import json

from odoo.tests.common import TransactionCase

from odoo.addons.kw_api.core.exceptions import KwApiError
from odoo.addons.kw_api.core.response import KwApiResponse


class TestWireContract(TransactionCase):

    def setUp(self):
        super().setUp()
        self.response = KwApiResponse(self.env)

    @staticmethod
    def _body(resp):
        return json.loads(resp.get_data(as_text=True))

    def test_ok_shape(self):
        resp = self.response.ok({'id': 1, 'name': 'x'})
        self.assertEqual(resp.status_code, 200)
        self.assertIn('application/json', resp.content_type)
        self.assertEqual(self._body(resp), {'id': 1, 'name': 'x'})

    def test_ok_with_result_wrapper(self):
        self.env['ir.config_parameter'].sudo().set_param(
            'kw_api.kw_api_user_result_wrapper', '1')
        resp = self.response.ok({'id': 1})
        self.assertEqual(self._body(resp), {'result': {'id': 1}})

    def test_error_shape_nested(self):
        resp = self.response.error('data_error', 'broken', 400)
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(self._body(resp), {
            'error': {'code': 'data_error', 'message': 'broken'}})

    def test_error_shape_401_flat(self):
        resp = self.response.error('auth_error', 'no token', 401)
        self.assertEqual(resp.status_code, 401)
        self.assertEqual(self._body(resp), {
            'code': 'auth_error', 'message': 'no token'})

    def test_from_kw_error_uses_http_status(self):
        exc = KwApiError('forbidden', '403: Get forbidden', http_status=403)
        resp = self.response.from_kw_error(exc)
        self.assertEqual(resp.status_code, 403)
        self.assertEqual(self._body(resp)['error']['code'], 'forbidden')

    def test_paginated_shape_and_last_semantics(self):
        partners = self.env['res.partner'].sudo()
        for i in range(5):
            partners |= partners.create({'name': 'WireContract %s' % i})
        domain = [('id', 'in', partners.ids)]
        resp = self.response.paginated(
            self.env['res.partner'].sudo(), page_index=1, page_size=2,
            domain=domain)
        body = self._body(resp)
        self.assertEqual(
            set(body.keys()),
            {'content', 'totalElements', 'totalPages', 'numberOfElements',
             'number', 'last'})
        self.assertEqual(body['totalElements'], 5)
        self.assertEqual(body['totalPages'], 3)
        self.assertEqual(body['numberOfElements'], 2)
        self.assertEqual(body['number'], 1)
        self.assertFalse(body['last'])
        last_page = self.response.paginated(
            self.env['res.partner'].sudo(), page_index=2, page_size=2,
            domain=domain)
        self.assertTrue(self._body(last_page)['last'])
