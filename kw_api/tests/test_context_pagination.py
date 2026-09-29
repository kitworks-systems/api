from odoo.tests.common import TransactionCase, tagged

from odoo.addons.kw_api.core.context import KwApiContext
from odoo.addons.kw_api.core.exceptions import KwApiError


def _paginated_ctx():
    """A minimal KwApiContext-like object exposing only what
    parse_pagination() reads/writes, so the range-validation contract
    can be tested without building a full HTTP request/auth/logger
    stack (mirrors the FakeModel approach in
    test_api_search_pagination.py)."""
    ctx = KwApiContext.__new__(KwApiContext)
    ctx.routing = {'kw_paginate': True}
    ctx.page_index = 0
    ctx.page_size = 100
    return ctx


@tagged('post_install', '-at_install')
class TestParsePaginationRangeValidation(TransactionCase):
    """parse_pagination() (kw_api/core/context.py) converts pageIndex/
    pageSize via int() guarded by try/except, which only rejects
    non-numeric input. It never checks the resulting range, so a
    negative/zero pageSize or a negative pageIndex is accepted and
    later reaches the ORM search as an invalid LIMIT/OFFSET, causing a
    psycopg error (HTTP 500) instead of a clean KwApiError (HTTP 400)."""

    def test_negative_page_size_raises_kw_api_error(self):
        ctx = _paginated_ctx()
        with self.assertRaises(KwApiError):
            ctx.parse_pagination({'pageSize': '-1'})

    def test_zero_page_size_raises_kw_api_error(self):
        ctx = _paginated_ctx()
        with self.assertRaises(KwApiError):
            ctx.parse_pagination({'pageSize': '0'})

    def test_negative_page_index_raises_kw_api_error(self):
        ctx = _paginated_ctx()
        with self.assertRaises(KwApiError):
            ctx.parse_pagination({'pageIndex': '-1'})

    def test_range_error_carries_400_http_status(self):
        ctx = _paginated_ctx()
        try:
            ctx.parse_pagination({'pageSize': '-1'})
            self.fail('KwApiError was not raised for pageSize=-1')
        except KwApiError as e:
            self.assertEqual(e.http_status, 400)

    def test_valid_pagination_params_are_accepted(self):
        ctx = _paginated_ctx()
        ctx.parse_pagination({'pageSize': '2', 'pageIndex': '0'})
        self.assertEqual(ctx.page_size, 2)
        self.assertEqual(ctx.page_index, 0)

    def test_pagination_disabled_route_skips_validation(self):
        ctx = _paginated_ctx()
        ctx.routing = {}
        ctx.parse_pagination({'pageSize': '-1'})
        self.assertEqual(ctx.page_size, 100)
