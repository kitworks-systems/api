import json
from types import SimpleNamespace
from unittest.mock import patch

from psycopg2 import IntegrityError

from odoo.tests.common import TransactionCase

from odoo.addons.kw_api.core.context import MASK, mask_headers
from odoo.addons.kw_api.core.dispatcher import (
    INTEGRITY_ERROR_MESSAGE, KwApiDispatcher)
from odoo.addons.kw_api.core.exceptions import KwApiError
from odoo.addons.kw_api.core.logger import KwApiLogger
from odoo.addons.kw_api.core.response import KwApiResponse
from odoo.addons.kw_api.tools import str2bool


class TestStr2Bool(TransactionCase):

    def test_true_strings(self):
        for value in ('1', 'true', 'True', 'TRUE', 'yes', 'on', ' true '):
            self.assertTrue(str2bool(value), value)

    def test_false_strings(self):
        for value in ('0', 'false', 'False', 'no', 'off', '', 'junk'):
            self.assertFalse(str2bool(value), value)

    def test_missing_value_uses_default(self):
        self.assertFalse(str2bool(False))
        self.assertFalse(str2bool(None))
        self.assertTrue(str2bool(False, default=True))
        self.assertTrue(str2bool(None, default=True))
        self.assertTrue(str2bool(True))


class TestMaskHeaders(TransactionCase):

    def test_credential_headers_masked(self):
        secrets = {
            'Cookie': 'session_id=secret-session',
            'Authorization': 'Bearer secret-bearer',
            'access_token': 'secret-token',  # nosec B105
            'Access-Token': 'secret-hyphen-token',  # nosec B105
            'api_key': 'secret-key',
        }
        masked = mask_headers(dict(secrets, **{
            'Content-Type': 'application/json'}))
        for key, value in secrets.items():
            self.assertTrue(masked[key].endswith(MASK), key)
            self.assertNotIn(value, masked[key], key)
        self.assertEqual(masked['Content-Type'], 'application/json')


DISPATCHER_LOGGER = 'odoo.addons.kw_api.core.dispatcher'
SQL_ERROR = ('duplicate key value violates unique constraint '
             '"res_partner_ref_uniq"\nDETAIL:  Key (ref)=(SECRET) '
             'already exists.')


class TestDispatcherErrorFallbacks(TransactionCase):

    def _dispatcher(self):
        dispatcher = KwApiDispatcher.__new__(KwApiDispatcher)
        dispatcher.request = SimpleNamespace(env=self.env)
        return dispatcher

    def test_kw_error_without_ctx_keeps_status(self):
        response = self._dispatcher().handle_error(
            KwApiError('auth_error', 'no token', http_status=401))
        self.assertEqual(response.status_code, 401)

    def test_integrity_error_with_ctx_returns_400(self):
        dispatcher = self._dispatcher()
        dispatcher.request = SimpleNamespace(env=SimpleNamespace(
            cr=SimpleNamespace(rollback=lambda: None)))
        dispatcher.ctx = SimpleNamespace(
            logger=KwApiLogger(self.env, None),
            response=KwApiResponse(self.env))
        with self.assertLogs(DISPATCHER_LOGGER, level='WARNING') as logs:
            response = dispatcher.handle_error(IntegrityError(SQL_ERROR))
        self.assertEqual(response.status_code, 400)
        message = json.loads(response.get_data())['error']['message']
        self.assertEqual(message, INTEGRITY_ERROR_MESSAGE)
        self.assertNotIn('res_partner_ref_uniq', response.get_data(
            as_text=True))
        self.assertIn('res_partner_ref_uniq', logs.output[0])

    def test_integrity_error_in_dispatch_hides_details(self):
        def endpoint(**kw):
            raise IntegrityError(SQL_ERROR)

        dispatcher = self._dispatcher()
        dispatcher.request = SimpleNamespace(
            db=False, params={},
            env=SimpleNamespace(cr=SimpleNamespace(rollback=lambda: None)))
        dispatcher.ctx = SimpleNamespace(response=KwApiResponse(self.env))
        dispatcher._early_error = None
        with patch.object(KwApiDispatcher, '_build_params',
                          return_value={}), \
                self.assertLogs(DISPATCHER_LOGGER, level='WARNING') as logs:
            response = dispatcher.dispatch(endpoint, {})
        self.assertEqual(response.status_code, 400)
        body = response.get_data(as_text=True)
        self.assertEqual(
            json.loads(body)['error']['message'], INTEGRITY_ERROR_MESSAGE)
        self.assertNotIn('SECRET', body)
        self.assertIn('SECRET', logs.output[0])
