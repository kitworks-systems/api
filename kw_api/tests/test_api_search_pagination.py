from unittest.mock import patch

from odoo import models as odoo_models
from odoo.tests.common import TransactionCase, tagged


class FakeModel:
    """Minimal stand-in exposing only the ``_order`` attribute that
    ``_api_search_order`` reads, so its branches can be tested without
    touching the database."""

    def __init__(self, order):
        self._order = order


class TestApiSearchOrder(TransactionCase):

    def setUp(self):
        super().setUp()
        self.alien = self.env['kw.api.alien']

    def test_appends_id_when_missing(self):
        self.assertEqual(
            self.alien._api_search_order(FakeModel('name')), 'name, id')

    def test_multi_field_order_appends_id(self):
        self.assertEqual(
            self.alien._api_search_order(FakeModel('name, code desc')),
            'name, code desc, id')

    def test_keeps_order_when_id_already_present(self):
        self.assertEqual(
            self.alien._api_search_order(
                FakeModel('complete_name, id desc')),
            'complete_name, id desc')

    def test_id_token_detected_case_insensitively(self):
        self.assertEqual(
            self.alien._api_search_order(FakeModel('Name, ID DESC')),
            'Name, ID DESC')

    def test_empty_order_defaults_to_id(self):
        self.assertEqual(self.alien._api_search_order(FakeModel('')), 'id')
        self.assertEqual(self.alien._api_search_order(FakeModel(None)), 'id')


@tagged('post_install', '-at_install')
class TestApiSearchPagination(TransactionCase):
    """res.partner.category orders by the non-unique 'name' field, which
    makes it a convenient stand-in (no extra fixture model needed) for
    checking that pagination stays stable once the id tie-breaker is
    applied by _api_search_order."""

    def setUp(self):
        super().setUp()
        self.alien = self.env['kw.api.alien']
        Category = self.env['res.partner.category'].sudo()
        categories = Category
        for _i in range(25):
            categories |= Category.create({'name': 'PagTie'})
        self.categories = categories
        self.domain = [('id', 'in', self.categories.ids)]

    @staticmethod
    def _spy_on_search(model_name, calls):
        original_search = odoo_models.BaseModel.search

        def spy_search(rec_self, *args, **kwargs):
            if rec_self._name == model_name:
                calls.append((args, kwargs))
            return original_search(rec_self, *args, **kwargs)

        return patch.object(odoo_models.BaseModel, 'search', spy_search)

    def test_limit_offset_and_order_forwarded_to_orm_search(self):
        calls = []
        with self._spy_on_search('res.partner.category', calls):
            result = self.alien.api_search(
                model_name='res.partner.category', domain=self.domain,
                limit=10, offset=5)

        self.assertEqual(len(result), 10)
        self.assertTrue(calls, 'model.search was never called')
        _args, kwargs = calls[-1]
        self.assertEqual(kwargs.get('limit'), 10)
        self.assertEqual(kwargs.get('offset'), 5)
        self.assertIn('id', kwargs.get('order') or '')

    def test_no_limit_offset_keeps_order_unset(self):
        calls = []
        with self._spy_on_search('res.partner.category', calls):
            self.alien.api_search(
                model_name='res.partner.category', domain=self.domain)

        self.assertTrue(calls, 'model.search was never called')
        _args, kwargs = calls[-1]
        self.assertIsNone(kwargs.get('order'))
        self.assertIsNone(kwargs.get('limit'))
        self.assertIsNone(kwargs.get('offset'))

    def test_pages_are_stable_without_duplicates_or_gaps(self):
        page1 = self.alien.api_search(
            model_name='res.partner.category', domain=self.domain,
            limit=10, offset=0)
        page2 = self.alien.api_search(
            model_name='res.partner.category', domain=self.domain,
            limit=10, offset=10)
        page3 = self.alien.api_search(
            model_name='res.partner.category', domain=self.domain,
            limit=10, offset=20)

        self.assertEqual(len(page1), 10)
        self.assertEqual(len(page2), 10)
        self.assertEqual(len(page3), 5)

        all_ids = page1.ids + page2.ids + page3.ids
        self.assertEqual(
            len(all_ids), len(set(all_ids)),
            'pages overlap: duplicate ids returned across pages')
        self.assertEqual(
            set(all_ids), set(self.categories.ids),
            'pages have gaps: some ids were never returned')


@tagged('post_install', '-at_install')
class TestApiSearchCount(TransactionCase):

    def setUp(self):
        super().setUp()
        self.alien = self.env['kw.api.alien']
        Category = self.env['res.partner.category'].sudo()
        categories = Category
        for _i in range(7):
            categories |= Category.create({'name': 'CountTie'})
        self.categories = categories
        self.domain = [('id', 'in', self.categories.ids)]

    def test_default_path_returns_int_matching_domain(self):
        result = self.alien.api_search_count(
            model_name='res.partner.category', domain=self.domain)
        self.assertIsInstance(result, int)
        self.assertEqual(result, 7)

    def test_matches_api_search_domain_exactly(self):
        narrowed = self.domain + [('name', '=', 'CountTie')]
        result = self.alien.api_search_count(
            model_name='res.partner.category', domain=narrowed)
        self.assertEqual(result, 7)

        narrowed_empty = self.domain + [('name', '=', 'NoSuchName')]
        result_empty = self.alien.api_search_count(
            model_name='res.partner.category', domain=narrowed_empty)
        self.assertEqual(result_empty, 0)


class TestApiBuildDomain(TransactionCase):

    def setUp(self):
        super().setUp()
        self.alien = self.env['kw.api.alien']

    def test_no_domain_defaults_to_empty_list(self):
        self.assertEqual(self.alien._api_build_domain(), [])

    def test_string_domain_is_parsed(self):
        domain = self.alien._api_build_domain(
            domain="[('name', '=', 'x')]")
        self.assertEqual(domain, [('name', '=', 'x')])

    def test_invalid_string_domain_falls_back_to_empty(self):
        domain = self.alien._api_build_domain(domain="not a domain !!!")
        self.assertEqual(domain, [])

    def test_update_date_appends_write_date_condition(self):
        domain = self.alien._api_build_domain(
            domain=[], update_date='2020-01-01 00:00:00')
        self.assertEqual(len(domain), 1)
        field, operator, _value = domain[0]
        self.assertEqual(field, 'write_date')
        self.assertEqual(operator, '>')

    def test_update_date_combines_with_existing_domain(self):
        domain = self.alien._api_build_domain(
            domain=[('name', '=', 'x')],
            update_date='2020-01-01 00:00:00')
        self.assertEqual(len(domain), 2)
        self.assertEqual(domain[0], ('name', '=', 'x'))
        self.assertEqual(domain[1][0], 'write_date')
