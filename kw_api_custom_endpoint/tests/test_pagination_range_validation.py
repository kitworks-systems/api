from odoo.tests.common import HttpCase, tagged


@tagged('-at_install', 'post_install')
class TestPaginationRangeValidationHttp(HttpCase):
    """End-to-end reproduction of the pagination range-validation bug:
    ``parse_pagination`` in ``kw_api/core/context.py`` only guards
    against non-integer pageIndex/pageSize (int() + try/except) but
    never checks their range. ``pageSize=-1``/``pageIndex=-1`` reach
    the ORM search as an invalid negative LIMIT/OFFSET and blow up with
    a psycopg error (HTTP 500); ``pageSize=0`` is valid SQL (``LIMIT
    0``) so it does not crash, but must still be rejected as a bad
    client request (HTTP 400), not silently accepted with an empty
    page. By contract all three cases must return a clean KwApiError
    -> HTTP 400 with a reason, never a raw 500."""

    def setUp(self):
        super().setUp()
        Category = self.env['res.partner.category'].sudo()
        records = Category
        for i in range(3):
            records |= Category.create({'name': 'RangeValidation %s' % i})
        self.records = records

        model = self.env['ir.model'].sudo().search(
            [('model', '=', 'res.partner.category')], limit=1)
        self.endpoint = self.env['kw.api.custom.endpoint'].sudo().create({
            'name': 'Range validation endpoint',
            'api_name': 'test_range_validation',
            'is_paginated': True,
            'is_api_key_required': False,
            'is_token_required': False,  # nosec B105
            'is_log_enabled': False,
            'is_list_enabled': True,
            'respect_acl': False,
            'model_id': model.id,
            'domain': "[('id', 'in', %s)]" % self.records.ids,
        })

    def _get(self, **query):
        url = '/kw_api/custom/test_range_validation'
        if query:
            url += '?' + '&'.join(
                '%s=%s' % (k, v) for k, v in query.items())
        return self.url_open(url)

    def _assert_bad_pagination_400(self, resp):
        self.assertEqual(resp.status_code, 400, resp.text)
        body = resp.json()
        self.assertIn('error', body, resp.text)
        self.assertTrue(
            (body['error'].get('message') or '').strip(),
            'error body should carry a non-empty reason')

    def test_negative_page_size_returns_400(self):
        resp = self._get(pageIndex=0, pageSize=-1)
        self._assert_bad_pagination_400(resp)

    def test_zero_page_size_returns_400(self):
        resp = self._get(pageIndex=0, pageSize=0)
        self._assert_bad_pagination_400(resp)

    def test_negative_page_index_returns_400(self):
        resp = self._get(pageIndex=-1, pageSize=2)
        self._assert_bad_pagination_400(resp)

    def test_valid_pagination_params_still_ok(self):
        resp = self._get(pageIndex=0, pageSize=2)
        self.assertEqual(resp.status_code, 200, resp.text)
