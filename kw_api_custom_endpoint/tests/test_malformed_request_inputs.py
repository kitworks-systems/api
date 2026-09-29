import urllib.parse

from odoo.tests.common import HttpCase, tagged


@tagged('-at_install', 'post_install')
class TestMalformedObjIdPathSegment(HttpCase):
    """The <obj_id> path segment of /kw_api/custom/<api_name>/<obj_id> is
    fully client-controlled and must never crash the endpoint, whatever
    garbage is supplied instead of a real id."""

    def setUp(self):
        super().setUp()
        Category = self.env['res.partner.category'].sudo()
        self.record = Category.create({'name': 'ObjIdFixture'})

        model = self.env['ir.model'].sudo().search(
            [('model', '=', 'res.partner.category')], limit=1)
        self.endpoint = self.env['kw.api.custom.endpoint'].sudo().create({
            'name': 'ObjId endpoint',
            'api_name': 'test_obj_id',
            'is_paginated': False,
            'is_api_key_required': False,
            'is_token_required': False,  # nosec B105
            'is_log_enabled': False,
            'is_get_enabled': True,
            'respect_acl': False,
            'model_id': model.id,
        })

    def _get(self, obj_id):
        return self.url_open(
            '/kw_api/custom/test_obj_id/%s'
            % urllib.parse.quote(str(obj_id), safe=''))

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
        body = resp.json()
        self.assertTrue(
            'error' in body or 'code' in body,
            '%s: expected a KwApi-shaped body, got: %s' % (label, body))
        return body

    def test_non_numeric_obj_id_is_not_500(self):
        resp = self._get('abc')
        self._assert_kw_shaped_non_5xx(resp, 'obj_id=abc')

    def test_negative_obj_id_is_not_500(self):
        resp = self._get(-5)
        self._assert_kw_shaped_non_5xx(resp, 'obj_id=-5')

    def test_nonexistent_obj_id_is_not_500(self):
        resp = self._get(self.record.id + 999999)
        self._assert_kw_shaped_non_5xx(resp, 'obj_id=<nonexistent>')

    def test_injection_like_obj_id_is_not_500(self):
        resp = self._get('1; DROP TABLE res_partner--')
        self._assert_kw_shaped_non_5xx(resp, 'obj_id=<sql-injection-like>')


@tagged('-at_install', 'post_install')
class TestMalformedSearchFilterValue(HttpCase):
    """A searchable field's value is client-controlled free text on the
    wire; feeding it garbage relative to the underlying field's type
    (e.g. non-numeric text for a many2one) must not crash the search."""

    def setUp(self):
        super().setUp()
        Category = self.env['res.partner.category'].sudo()
        self.record = Category.create({'name': 'FilterFixture'})

        model = self.env['ir.model'].sudo().search(
            [('model', '=', 'res.partner.category')], limit=1)
        parent_field = self.env['ir.model.fields'].sudo().search(
            [('model', '=', 'res.partner.category'),
             ('name', '=', 'parent_id')], limit=1)
        self.endpoint = self.env['kw.api.custom.endpoint'].sudo().create({
            'name': 'Filter garbage endpoint',
            'api_name': 'test_filter_garbage',
            'is_paginated': True,
            'is_api_key_required': False,
            'is_token_required': False,  # nosec B105
            'is_log_enabled': False,
            'is_list_enabled': True,
            'respect_acl': False,
            'model_id': model.id,
            'domain': "[('id', '=', %s)]" % self.record.id,
            'field_ids': [
                (0, 0, {
                    'model_field_id': parent_field.id,
                    'is_searchable': True,
                }),
            ],
        })

    def _get(self, **query):
        pairs = '&'.join(
            '%s=%s' % (key, urllib.parse.quote(str(value), safe=''))
            for key, value in query.items())
        url = '/kw_api/custom/test_filter_garbage'
        if pairs:
            url += '?' + pairs
        return self.url_open(url)

    def test_non_numeric_relation_filter_value_is_not_500(self):
        resp = self._get(pageIndex=0, pageSize=10, parent_id='not-a-number')
        self.assertLess(
            resp.status_code, 500,
            'garbage many2one filter value: got HTTP %s, body: %s'
            % (resp.status_code, resp.text))
        content_type = resp.headers.get('Content-Type', '')
        self.assertIn(
            'application/json', content_type,
            'garbage many2one filter value: expected JSON content type, '
            'got %r; body: %s' % (content_type, resp.text))
