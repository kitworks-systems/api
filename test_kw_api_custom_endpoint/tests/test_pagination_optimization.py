from unittest.mock import patch

from odoo import models as odoo_models
from odoo.tests.common import HttpCase, TransactionCase, tagged

PAGINATED_KEYS = {
    'content', 'code', 'totalElements', 'totalPages', 'numberOfElements',
    'number', 'last',
}


@tagged('-at_install', 'post_install')
class TestPaginationWireContract(HttpCase):

    def setUp(self):
        super().setUp()
        Paginate = self.env['kw.api.test.paginate'].sudo()
        records = Paginate
        for i in range(25):
            records |= Paginate.create({'name': 'p%s' % i})
        self.records = records

        model = self.env['ir.model'].sudo().search(
            [('model', '=', 'kw.api.test.paginate')], limit=1)

        self.endpoint = self.env['kw.api.custom.endpoint'].sudo().create({
            'name': 'Paginate endpoint',
            'api_name': 'test_paginate',
            'is_paginated': True,
            'is_api_key_required': False,
            'is_token_required': False,  # nosec B105
            'is_log_enabled': False,
            'is_list_enabled': True,
            'respect_acl': False,
            'model_id': model.id,
        })
        self.empty_endpoint = self.env['kw.api.custom.endpoint'].sudo(
        ).create({
            'name': 'Paginate empty endpoint',
            'api_name': 'test_paginate_empty',
            'is_paginated': True,
            'is_api_key_required': False,
            'is_token_required': False,  # nosec B105
            'is_log_enabled': False,
            'is_list_enabled': True,
            'respect_acl': False,
            'model_id': model.id,
            'domain': "[('id', '=', -1)]",
        })
        self.flat_endpoint = self.env['kw.api.custom.endpoint'].sudo(
        ).create({
            'name': 'Paginate flat endpoint',
            'api_name': 'test_paginate_flat',
            'is_paginated': False,
            'is_api_key_required': False,
            'is_token_required': False,  # nosec B105
            'is_log_enabled': False,
            'is_list_enabled': True,
            'respect_acl': False,
            'model_id': model.id,
        })

    def _get_json(self, api_name, **query):
        url = '/kw_api/custom/%s' % api_name
        if query:
            url += '?' + '&'.join(
                '%s=%s' % (k, v) for k, v in query.items())
        resp = self.url_open(url)
        self.assertEqual(resp.status_code, 200)
        return resp.json()

    def test_response_shape_matches_contract(self):
        body = self._get_json('test_paginate', pageIndex=0, pageSize=10)
        self.assertEqual(set(body.keys()), PAGINATED_KEYS)
        self.assertEqual(body['code'], '200')
        self.assertEqual(body['totalElements'], 25)
        self.assertEqual(body['totalPages'], 3)
        self.assertEqual(body['numberOfElements'], 10)
        self.assertEqual(body['number'], 0)
        self.assertFalse(body['last'])

    def test_first_middle_last_page(self):
        first = self._get_json('test_paginate', pageIndex=0, pageSize=10)
        self.assertEqual(first['numberOfElements'], 10)
        self.assertFalse(first['last'])

        middle = self._get_json('test_paginate', pageIndex=1, pageSize=10)
        self.assertEqual(middle['numberOfElements'], 10)
        self.assertFalse(middle['last'])

        last = self._get_json('test_paginate', pageIndex=2, pageSize=10)
        self.assertEqual(last['numberOfElements'], 5)
        self.assertTrue(last['last'])

    def test_page_beyond_range_returns_empty_content(self):
        body = self._get_json('test_paginate', pageIndex=5, pageSize=10)
        self.assertEqual(body['content'], [])
        self.assertEqual(body['numberOfElements'], 0)
        self.assertEqual(body['totalElements'], 25)
        self.assertEqual(body['totalPages'], 3)
        self.assertTrue(body['last'])

    def test_empty_result_zero_records(self):
        body = self._get_json(
            'test_paginate_empty', pageIndex=0, pageSize=10)
        self.assertEqual(body['content'], [])
        self.assertEqual(body['totalElements'], 0)
        self.assertEqual(body['totalPages'], 0)
        self.assertEqual(body['numberOfElements'], 0)
        self.assertTrue(body['last'])

    def test_is_paginated_false_returns_full_flat_list(self):
        body = self._get_json(
            'test_paginate_flat', pageIndex=0, pageSize=5)
        self.assertEqual(set(body.keys()), {'content', 'code'})
        self.assertEqual(len(body['content']), 25)

    def test_pages_are_stable_without_duplicates_or_gaps(self):
        seen_ids = []
        for page_index in range(3):
            body = self._get_json(
                'test_paginate', pageIndex=page_index, pageSize=10)
            seen_ids += [item['id'] for item in body['content']]

        self.assertEqual(
            len(seen_ids), len(set(seen_ids)),
            'pages overlap: duplicate ids returned across pages')
        self.assertEqual(
            set(seen_ids), set(self.records.ids),
            'pages have gaps: some ids were never returned')

    def test_pagination_executes_in_db_not_python(self):
        calls = []
        original_search = odoo_models.BaseModel.search

        def spy_search(rec_self, *args, **kwargs):
            if rec_self._name == 'kw.api.test.paginate':
                calls.append(kwargs)
            return original_search(rec_self, *args, **kwargs)

        with patch.object(odoo_models.BaseModel, 'search', spy_search):
            self._get_json('test_paginate', pageIndex=1, pageSize=10)

        self.assertTrue(calls, 'model.search was never called')
        kwargs = calls[-1]
        self.assertEqual(kwargs.get('limit'), 10)
        self.assertEqual(kwargs.get('offset'), 10)
        self.assertIn('id', kwargs.get('order') or '')


@tagged('-at_install', 'post_install')
class TestPaginationHookFallback(HttpCase):
    """Regression guard: models exposing the legacy kw_api_search hook
    keep working through the full fetch + Python slice fallback path
    (DB-side pagination is intentionally skipped for them, see the `kw:`
    marker in custom_endpoint.py)."""

    def setUp(self):
        super().setUp()
        Hook = self.env['kw.api.test.hooksearch'].sudo()
        records = Hook
        for i in range(7):
            records |= Hook.create({'name': 'h%s' % i})
        self.records = records

        model = self.env['ir.model'].sudo().search(
            [('model', '=', 'kw.api.test.hooksearch')], limit=1)
        self.endpoint = self.env['kw.api.custom.endpoint'].sudo().create({
            'name': 'Hook search endpoint',
            'api_name': 'test_hooksearch',
            'is_paginated': True,
            'is_api_key_required': False,
            'is_token_required': False,  # nosec B105
            'is_log_enabled': False,
            'is_list_enabled': True,
            'respect_acl': False,
            'model_id': model.id,
        })

    def _get_json(self, page_index, page_size=3):
        resp = self.url_open(
            '/kw_api/custom/test_hooksearch?pageIndex=%s&pageSize=%s'
            % (page_index, page_size))
        self.assertEqual(resp.status_code, 200)
        return resp.json()

    def test_hook_model_paginated_response_shape(self):
        first = self._get_json(0)
        self.assertEqual(set(first.keys()), PAGINATED_KEYS)
        self.assertEqual(first['totalElements'], 7)
        self.assertEqual(first['totalPages'], 3)
        self.assertEqual(first['numberOfElements'], 3)
        self.assertFalse(first['last'])

    def test_hook_model_last_page_and_no_gaps(self):
        last = self._get_json(2)
        self.assertEqual(last['numberOfElements'], 1)
        self.assertTrue(last['last'])

        seen_ids = []
        for page_index in range(3):
            body = self._get_json(page_index)
            seen_ids += [item['id'] for item in body['content']]
        self.assertEqual(len(seen_ids), len(set(seen_ids)))
        self.assertEqual(set(seen_ids), set(self.records.ids))


@tagged('post_install', '-at_install')
class TestApiSearchCountHookOnly(TransactionCase):
    """Direct regression test for the source-branch bug where
    api_search_count() returned a recordset instead of an int for models
    that only implement the legacy kw_api_search hook."""

    def test_hook_only_model_count_returns_int(self):
        Hook = self.env['kw.api.test.hooksearch'].sudo()
        records = Hook
        for i in range(5):
            records |= Hook.create({'name': 'count-h%s' % i})

        result = self.env['kw.api.alien'].api_search_count(
            model_name='kw.api.test.hooksearch',
            domain=[('id', 'in', records.ids)])

        self.assertIsInstance(result, int)
        self.assertNotIsInstance(result, odoo_models.BaseModel)
        self.assertEqual(result, 5)

    def test_dedicated_count_hook_takes_precedence(self):
        HookCount = self.env['kw.api.test.hookcount'].sudo()
        HookCount.create({'name': 'x'})

        result = self.env['kw.api.alien'].api_search_count(
            model_name='kw.api.test.hookcount', domain=[])

        # the dedicated hook always returns 999 regardless of the actual
        # row count, so seeing 999 proves it was used instead of falling
        # back to len(kw_api_search()), which would return 1
        self.assertEqual(result, 999)
