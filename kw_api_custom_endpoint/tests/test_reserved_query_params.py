from odoo.tests.common import HttpCase, tagged

RESERVED_KEYS = ('limit', 'offset', 'order', 'model_name', 'domain', 'user')


@tagged('-at_install', 'post_install')
class TestReservedQueryParamsRejected(HttpCase):
    """``kw.api.custom.endpoint.response()`` forwards raw client query
    params next to explicit keyword arguments of the same name when
    calling ``kw.api.alien.api_search``/``api_search_count`` (limit,
    offset, order, model_name, domain, user). By contract these six
    names are reserved for internal pagination/search plumbing and a
    client using any of them must get a clean HTTP 400 (KwApiError)
    telling them the param is reserved and to use pageSize/pageIndex
    for pagination instead -- never a 200 (silently ignored) and never
    a raw 500 (collision crash)."""

    def setUp(self):
        super().setUp()
        Category = self.env['res.partner.category'].sudo()
        records = Category
        for i in range(5):
            records |= Category.create({'name': 'ReservedParam %s' % i})
        self.records = records

        model = self.env['ir.model'].sudo().search(
            [('model', '=', 'res.partner.category')], limit=1)
        self.endpoint = self.env['kw.api.custom.endpoint'].sudo().create({
            'name': 'Reserved params endpoint',
            'api_name': 'test_reserved_params',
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
        url = '/kw_api/custom/test_reserved_params'
        if query:
            url += '?' + '&'.join(
                '%s=%s' % (k, v) for k, v in query.items())
        return self.url_open(url)

    def _assert_reserved_param_rejected(self, resp, param_name):
        self.assertEqual(resp.status_code, 400, resp.text)
        body = resp.json()
        self.assertIn('error', body, resp.text)
        self.assertIn('code', body['error'])
        message = (body['error'].get('message') or '').lower()
        self.assertIn(
            param_name, message,
            'error message should name the rejected param %r: %s'
            % (param_name, message))
        self.assertTrue(
            'pagesize' in message or 'pageindex' in message,
            'error message should point to pageSize/pageIndex: %s'
            % message)

    def test_limit_is_rejected_as_reserved(self):
        resp = self._get(pageIndex=0, pageSize=10, limit=5)
        self._assert_reserved_param_rejected(resp, 'limit')

    def test_offset_is_rejected_as_reserved(self):
        resp = self._get(pageIndex=0, pageSize=10, offset=5)
        self._assert_reserved_param_rejected(resp, 'offset')

    def test_order_is_rejected_as_reserved(self):
        resp = self._get(pageIndex=0, pageSize=10, order='name')
        self._assert_reserved_param_rejected(resp, 'order')

    def test_model_name_is_rejected_as_reserved(self):
        resp = self._get(pageIndex=0, pageSize=10, model_name='res.users')
        self._assert_reserved_param_rejected(resp, 'model_name')

    def test_domain_is_rejected_as_reserved(self):
        resp = self._get(pageIndex=0, pageSize=10, domain='[]')
        self._assert_reserved_param_rejected(resp, 'domain')

    def test_user_is_rejected_as_reserved(self):
        resp = self._get(pageIndex=0, pageSize=10, user=1)
        self._assert_reserved_param_rejected(resp, 'user')

    def test_pagination_still_works_without_reserved_params(self):
        first = self._get(pageIndex=0, pageSize=2)
        self.assertEqual(first.status_code, 200, first.text)
        first_body = first.json()
        self.assertEqual(first_body['number'], 0)
        self.assertEqual(first_body['numberOfElements'], 2)
        self.assertEqual(first_body['totalElements'], 5)
        self.assertFalse(first_body['last'])

        second = self._get(pageIndex=1, pageSize=2)
        second_body = second.json()
        third = self._get(pageIndex=2, pageSize=2)
        third_body = third.json()

        seen_ids = [item['id'] for item in first_body['content']]
        seen_ids += [item['id'] for item in second_body['content']]
        seen_ids += [item['id'] for item in third_body['content']]
        self.assertEqual(
            len(seen_ids), len(set(seen_ids)),
            'pages overlap: duplicate ids returned across pages')
        self.assertEqual(
            set(seen_ids), set(self.records.ids),
            'pages have gaps: some ids were never returned')
        self.assertTrue(third_body['last'])
