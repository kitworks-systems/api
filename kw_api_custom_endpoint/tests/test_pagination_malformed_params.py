import urllib.parse

from odoo.tests.common import HttpCase, tagged

from odoo.addons.kw_api.core.context import PG_BIGINT_MAX

# Garbage that int() rejects outright -> must be a clean 400, never a 500.
NON_NUMERIC_VALUES = (
    ('non_numeric', 'abc'),
    ('empty', ''),
    ('whitespace_only', ' '),
    ('decimal', '1.5'),
    ('decimal_leading_dot', '.5'),
    ('comma_decimal', '1,5'),
    ('scientific_lower', '1e9'),
    ('scientific_upper', '1E9'),
    ('double_sign', '--5'),
    ('long_garbage', 'x' * 4000),
    ('null_byte', '1\x00'),
    ('sql_injection_semicolon', '1; DROP TABLE res_partner--'),
    ('sql_injection_or', '1 OR 1=1'),
)

# Forms int() legitimately accepts. Not necessarily "wrong" input, but the
# contract only requires that they never blow up with a 500 -- whatever
# status the endpoint settles on for them is a deliberate choice.
ACCEPTED_SIGNED_OR_UNICODE_VALUES = (
    ('plus_sign', '+5'),
    ('surrounded_whitespace', ' 5 '),
    ('arabic_indic_digit_5', '٥'),  # "٥" == 5
    ('fullwidth_digit_5', '５'),  # "５" == 5
)

# int() has no upper bound, but PostgreSQL bigint does (max
# 9223372036854775807). These values pass int()/range validation and are
# only known to explode once they reach the ORM search / SQL layer.
BIGINT_OVERFLOW_VALUES = (
    ('int64_overflow', '9223372036854775808'),  # 2**63
    ('huge_overflow', str(10 ** 30)),
)

# Each factor individually fits comfortably under PG_BIGINT_MAX and passes
# the single-value checks, but pageIndex * pageSize (the SQL OFFSET) does
# not. The second pair mimics a plausible "client paged very far" request
# rather than obvious garbage.
PRODUCT_OVERFLOW_PAIRS = (
    ('two_to_the_40_each', 2 ** 40, 2 ** 40),  # 1099511627776 each
    ('plausible_deep_page', 10 ** 17, 100),  # page_index, page_size=100
)

# page_size=2 keeps both factors non-trivial while landing the product
# exactly on/around the PG_BIGINT_MAX boundary, to catch an off-by-one in
# the "> PG_BIGINT_MAX" product check from either side.
_HALF_MAX = PG_BIGINT_MAX // 2  # 4611686018427387903; *2 = MAX - 1

PRODUCT_BOUNDARY_OK_PAIRS = (
    ('product_equals_max', PG_BIGINT_MAX, 1),  # product == PG_BIGINT_MAX
    ('product_one_less_than_max', PG_BIGINT_MAX - 1, 1),
    ('product_max_minus_one_via_factors', _HALF_MAX, 2),  # == MAX - 1
)

PRODUCT_BOUNDARY_OVERFLOW_PAIR = (
    'product_max_plus_one_via_factors', _HALF_MAX + 1, 2,  # == MAX + 1
)


@tagged('-at_install', 'post_install')
class TestPaginationMalformedParams(HttpCase):
    """pageSize/pageIndex are the only two client-controlled inputs that
    reach LIMIT/OFFSET, so any garbage a client sends there must be
    rejected with a clean 400 KwApiError body -- never a raw 500 and
    never a silent 200 that masks the bad input."""

    def setUp(self):
        super().setUp()
        Category = self.env['res.partner.category'].sudo()
        records = Category
        for i in range(3):
            records |= Category.create({'name': 'Malformed %s' % i})
        self.records = records

        model = self.env['ir.model'].sudo().search(
            [('model', '=', 'res.partner.category')], limit=1)
        self.endpoint = self.env['kw.api.custom.endpoint'].sudo().create({
            'name': 'Malformed params endpoint',
            'api_name': 'test_malformed_params',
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
        pairs = '&'.join(
            '%s=%s' % (key, urllib.parse.quote(str(value), safe=''))
            for key, value in query.items())
        url = '/kw_api/custom/test_malformed_params'
        if pairs:
            url += '?' + pairs
        return self.url_open(url)

    def _assert_kw_shaped_non_5xx(self, resp, label):
        self.assertLess(
            resp.status_code, 500,
            '%s: got HTTP %s, body: %s'
            % (label, resp.status_code, resp.text))
        content_type = resp.headers.get('Content-Type', '')
        self.assertIn(
            'application/json', content_type,
            '%s: expected JSON content type, got %r; body: %s'
            % (label, content_type, resp.text))
        return resp.json()

    def _assert_bad_input_400(self, resp, label):
        body = self._assert_kw_shaped_non_5xx(resp, label)
        self.assertEqual(
            resp.status_code, 400,
            '%s: expected 400, got %s: %s'
            % (label, resp.status_code, resp.text))
        self.assertIn('error', body, '%s: %s' % (label, resp.text))
        return body

    def _assert_not_rejected(self, resp, label):
        body = self._assert_kw_shaped_non_5xx(resp, label)
        self.assertNotEqual(
            resp.status_code, 400,
            '%s: legitimate value was rejected with 400: %s'
            % (label, resp.text))
        return body

    def test_non_numeric_page_size_returns_400(self):
        for case_label, value in NON_NUMERIC_VALUES:
            label = 'pageSize=%r (%s)' % (value, case_label)
            with self.subTest(param='pageSize', case=case_label):
                resp = self._get(pageIndex=0, pageSize=value)
                self._assert_bad_input_400(resp, label)

    def test_non_numeric_page_index_returns_400(self):
        for case_label, value in NON_NUMERIC_VALUES:
            label = 'pageIndex=%r (%s)' % (value, case_label)
            with self.subTest(param='pageIndex', case=case_label):
                resp = self._get(pageIndex=value, pageSize=2)
                self._assert_bad_input_400(resp, label)

    def test_accepted_signed_and_unicode_digit_values_do_not_500(self):
        for case_label, value in ACCEPTED_SIGNED_OR_UNICODE_VALUES:
            label = 'pageSize=%r (%s)' % (value, case_label)
            with self.subTest(param='pageSize', case=case_label):
                resp = self._get(pageIndex=0, pageSize=value)
                self._assert_kw_shaped_non_5xx(resp, label)

    def test_bigint_overflow_page_size_returns_400(self):
        for case_label, value in BIGINT_OVERFLOW_VALUES:
            label = 'pageSize=%s (%s)' % (value, case_label)
            with self.subTest(param='pageSize', case=case_label):
                resp = self._get(pageIndex=0, pageSize=value)
                self._assert_bad_input_400(resp, label)

    def test_bigint_overflow_page_index_returns_400(self):
        for case_label, value in BIGINT_OVERFLOW_VALUES:
            label = 'pageIndex=%s (%s)' % (value, case_label)
            with self.subTest(param='pageIndex', case=case_label):
                resp = self._get(pageIndex=value, pageSize=2)
                self._assert_bad_input_400(resp, label)

    def test_repeated_page_size_param_is_deterministic_not_500(self):
        url = '/kw_api/custom/test_malformed_params?pageSize=1&pageSize=2'
        first = self.url_open(url)
        second = self.url_open(url)
        self.assertLess(first.status_code, 500, first.text)
        self.assertEqual(
            first.status_code, second.status_code,
            'repeated pageSize must resolve to the same status every time')
        self.assertEqual(
            first.json(), second.json(),
            'repeated pageSize must resolve to the same body every time')

    def test_product_overflow_returns_400(self):
        """Each factor individually fits in a bigint and clears the
        single-value checks, but pageIndex * pageSize -- used as the SQL
        OFFSET -- overflows PG_BIGINT_MAX. This must still be a clean
        400, not a psycopg bigint-out-of-range 500."""
        for case_label, page_index, page_size in PRODUCT_OVERFLOW_PAIRS:
            label = 'pageIndex=%s pageSize=%s (%s)' % (
                page_index, page_size, case_label)
            with self.subTest(case=case_label):
                resp = self._get(pageIndex=page_index, pageSize=page_size)
                self._assert_bad_input_400(resp, label)

    def test_product_at_or_below_bigint_max_is_not_rejected(self):
        """Boundary/off-by-one guard: a product exactly at
        PG_BIGINT_MAX, or just under it, is a legitimate (if extreme)
        pagination request and must not be rejected."""
        for case_label, page_index, page_size in PRODUCT_BOUNDARY_OK_PAIRS:
            label = 'pageIndex=%s pageSize=%s (%s)' % (
                page_index, page_size, case_label)
            with self.subTest(case=case_label):
                resp = self._get(pageIndex=page_index, pageSize=page_size)
                self._assert_not_rejected(resp, label)

    def test_product_one_over_bigint_max_is_rejected(self):
        """Symmetric off-by-one guard: a product exactly one past
        PG_BIGINT_MAX must be rejected, confirming the boundary check is
        a strict '>' and not silently permissive."""
        case_label, page_index, page_size = PRODUCT_BOUNDARY_OVERFLOW_PAIR
        label = 'pageIndex=%s pageSize=%s (%s)' % (
            page_index, page_size, case_label)
        resp = self._get(pageIndex=page_index, pageSize=page_size)
        self._assert_bad_input_400(resp, label)

    def test_page_size_alone_at_bigint_max_is_not_rejected(self):
        """No business ceiling on page size by itself: with pageIndex=0
        the product is 0, well under PG_BIGINT_MAX, so pageSize sitting
        exactly at the technical bigint bound must be accepted."""
        resp = self._get(pageIndex=0, pageSize=PG_BIGINT_MAX)
        self._assert_not_rejected(
            resp, 'pageIndex=0 pageSize=%s (page_size_alone_at_max)'
            % PG_BIGINT_MAX)
