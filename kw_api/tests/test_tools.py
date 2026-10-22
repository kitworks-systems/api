from types import SimpleNamespace

from psycopg2 import IntegrityError

from odoo.tests.common import TransactionCase

from odoo.addons.kw_api.core.dispatcher import KwApiDispatcher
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


class TestDispatcherErrorFallbacks(TransactionCase):

    def _dispatcher(self):
        dispatcher = KwApiDispatcher.__new__(KwApiDispatcher)
        # since 20.0 Dispatcher.request is a property over a weakref
        request = SimpleNamespace(env=self.env)
        dispatcher._request = lambda: request
        return dispatcher

    def test_kw_error_without_ctx_keeps_status(self):
        response = self._dispatcher().handle_error(
            KwApiError('auth_error', 'no token', http_status=401))
        self.assertEqual(response.status_code, 401)

    def test_integrity_error_with_ctx_returns_400(self):
        dispatcher = self._dispatcher()
        request = SimpleNamespace(env=SimpleNamespace(
            cr=SimpleNamespace(rollback=lambda: None)))
        dispatcher._request = lambda: request
        dispatcher.ctx = SimpleNamespace(
            logger=KwApiLogger(self.env, None),
            response=KwApiResponse(self.env))
        response = dispatcher.handle_error(IntegrityError('duplicate key'))
        self.assertEqual(response.status_code, 400)
