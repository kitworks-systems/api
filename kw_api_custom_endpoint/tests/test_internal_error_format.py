from unittest.mock import patch

from odoo import models as odoo_models
from odoo.tests.common import HttpCase, tagged
from odoo.tools import mute_logger


@tagged('-at_install', 'post_install')
class TestInternalErrorResponseFormat(HttpCase):
    """Whatever fix lands for reserved-param rejection and pageSize/
    pageIndex range validation, a genuinely unexpected internal failure
    unrelated to either of those (e.g. a database-level error) must
    still surface through KwApiDispatcher.handle_error as a structured
    KwApi JSON error body (``{"error": {"code": ..., "message": ...}}``)
    with an application/json content type, never as a raw Odoo HTML
    traceback page. The HTTP status for such a real internal failure
    stays 500 -- a genuine internal bug must not be masked as a 400.

    The failure is intentionally provoked (SELECT 1/0), so the
    resulting ERROR-level tracebacks logged by sql_db/dispatcher/http
    are expected noise and are muted -- same pattern as
    test_error_sanitization.py's TestErrorSanitization tests."""

    def setUp(self):
        super().setUp()
        Category = self.env['res.partner.category'].sudo()
        self.record = Category.create({'name': 'InternalErrorFixture'})

        model = self.env['ir.model'].sudo().search(
            [('model', '=', 'res.partner.category')], limit=1)
        self.endpoint = self.env['kw.api.custom.endpoint'].sudo().create({
            'name': 'Internal error endpoint',
            'api_name': 'test_internal_error',
            'is_paginated': True,
            'is_api_key_required': False,
            'is_token_required': False,  # nosec B105
            'is_log_enabled': False,
            'is_list_enabled': True,
            'respect_acl': False,
            'model_id': model.id,
            'domain': "[('id', '=', %s)]" % self.record.id,
        })

    def _run_with_broken_search(self, url):
        """Force a real, unrelated SQL-level failure (division by
        zero) the first time res.partner.category.search() runs, so
        the underlying cursor transaction is genuinely poisoned -- the
        same class of failure a real, unpredicted internal bug would
        cause, independent of any input-validation fix."""
        original_search = odoo_models.BaseModel.search

        def broken_search(rec_self, *args, **kwargs):
            if rec_self._name == 'res.partner.category':
                rec_self.env.cr.execute('SELECT 1/0')
            return original_search(rec_self, *args, **kwargs)

        with patch.object(odoo_models.BaseModel, 'search', broken_search):
            return self.url_open(url)

    @mute_logger(
        'odoo.sql_db',
        'odoo.addons.kw_api.core.dispatcher',
        'odoo.http',
    )
    def test_unexpected_db_error_returns_structured_json_body(self):
        resp = self._run_with_broken_search(
            '/kw_api/custom/test_internal_error?pageIndex=0&pageSize=10')
        self.assertIn(
            'application/json', resp.headers.get('Content-Type', ''),
            resp.text)
        body = resp.json()
        self.assertIn('error', body, resp.text)
        self.assertIn('code', body['error'])
        self.assertIn('message', body['error'])

    @mute_logger(
        'odoo.sql_db',
        'odoo.addons.kw_api.core.dispatcher',
        'odoo.http',
    )
    def test_unexpected_db_error_keeps_500_status(self):
        resp = self._run_with_broken_search(
            '/kw_api/custom/test_internal_error?pageIndex=0&pageSize=10')
        self.assertEqual(resp.status_code, 500, resp.text)
