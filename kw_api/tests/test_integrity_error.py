import base64
from contextlib import contextmanager
from unittest.mock import patch

from psycopg2 import IntegrityError

from odoo.exceptions import UserError, ValidationError
from odoo.http import request
from odoo.sql_db import db_connect
from odoo.tests.common import HttpCase, tagged
from odoo.tools import mute_logger

from odoo.addons.kw_api.controllers.attachment_controller import (
    AttachmentController)
from odoo.addons.kw_api.core.dispatcher import INTEGRITY_ERROR_MESSAGE

DISPATCHER_LOGGER = 'odoo.addons.kw_api.core.dispatcher'
CONSTRAINT = 'kw_api_token_name_uniq'
CLIENT_TEXT = 'Text for the client'
NUL_TEXT = 'text a\x00b'


@tagged('-at_install', 'post_install')
class TestIntegrityError(HttpCase):
    """A database integrity error raised by the final flush, after the
    endpoint has returned, reaches the client without database details;
    an error raised by the endpoint itself keeps its text.

    The endpoint is the attachment read route, its access check is
    replaced with the code under test."""
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.attachment = cls.env['ir.attachment'].sudo().create({
            'name': 'integrity.txt', 'datas': base64.b64encode(b'content')})
        cls.first, cls.second = cls.env['kw.api.token'].sudo().create([
            {'user_id': cls.env.ref('base.user_admin').id}
            for dummy in range(2)])

    def _request_running(self, code):
        with patch.object(
                AttachmentController, 'check_api_key', staticmethod(code)):
            return self.url_open('/kw_api/attachment/%s' % self.attachment.id)

    def _duplicate_name(self):
        first_id, second_id = self.first.id, self.second.id

        def duplicate_name(ctx, **kw):
            tokens = request.env['kw.api.token'].sudo()
            # not flushed here: the constraint fails after the endpoint
            tokens.browse(second_id).name = tokens.browse(first_id).name

        return duplicate_name

    @contextmanager
    def _real_transaction(self, records):
        with db_connect(self.env.cr.dbname).cursor() as cr:
            yield records.with_env(records.env(cr=cr))

    def _find_logs(self, log_model):
        return log_model.sudo().search([
            ('name', '=like',
             '%%/kw_api/attachment/%s' % self.attachment.id)])

    def _delete_logs(self):
        with self._real_transaction(self.env['kw.http.request.log']) as logs:
            self._find_logs(logs).unlink()

    def _assert_error_logged(self, code, error):
        """Run ``code`` in a request answered with 400 and check its log.

        In test mode all cursors share one transaction, so the rollback
        after the error would also delete the log row. The log is written
        in real transactions here, as in production, and then removed."""
        log_model = self.env['kw.http.request.log']
        self.addCleanup(self._delete_logs)

        def in_new_transaction(records, lock=False, no_raise=False):
            return self._real_transaction(records)

        with patch.object(
                type(log_model), '_in_new_transaction', in_new_transaction), \
                self.assertLogs(DISPATCHER_LOGGER, level='WARNING'):
            resp = self._request_running(code)
        self.assertEqual(resp.status_code, 400, resp.text)
        with self._real_transaction(log_model) as logs:
            log = self._find_logs(logs)
            self.assertEqual(len(log), 1)
            self.assertEqual(log.code, '400')
            self.assertIn(error, log.error or '')
            self.assertTrue(log.process_time)

    @mute_logger('odoo.sql_db')
    def test_final_flush_error_logged(self):
        self._assert_error_logged(self._duplicate_name(), CONSTRAINT)

    def test_user_error_with_nul_logged(self):
        def refuse(ctx, **kw):
            raise UserError(NUL_TEXT)

        self._assert_error_logged(refuse, 'text ab')

    @mute_logger('odoo.sql_db')
    def test_final_flush_error_hides_details(self):
        with self.assertLogs(DISPATCHER_LOGGER, level='WARNING') as logs:
            resp = self._request_running(self._duplicate_name())
        self.assertEqual(resp.status_code, 400, resp.text)
        self.assertEqual(
            resp.json()['error'],
            {'code': 'error', 'message': INTEGRITY_ERROR_MESSAGE})
        self.assertIn(CONSTRAINT, '\n'.join(logs.output))

    def test_endpoint_validation_error_keeps_text(self):
        def refuse(ctx, **kw):
            raise ValidationError(CLIENT_TEXT)

        self._assert_client_text(refuse)

    def test_endpoint_error_from_integrity_error_keeps_text(self):
        def refuse(ctx, **kw):
            raise ValidationError(CLIENT_TEXT) \
                from IntegrityError('database details')

        self._assert_client_text(refuse)

    def _assert_client_text(self, code):
        with self.assertLogs(DISPATCHER_LOGGER, level='WARNING'):
            resp = self._request_running(code)
        self.assertEqual(resp.status_code, 400, resp.text)
        self.assertEqual(resp.json()['error']['code'], 'user_error')
        self.assertEqual(resp.json()['error']['message'], CLIENT_TEXT)
