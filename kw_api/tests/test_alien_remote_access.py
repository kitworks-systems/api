import json

from odoo.tests.common import (
    HttpCase, new_test_user, tagged, xmlrpclib)

ALIEN_MODEL = 'kw.api.alien'
ALIEN_CALLS = {
    'api_get_inbound_field_pairs': [False],
    'api_get_outbound_field_pairs': [False],
    'api_get_data': [[]],
    'api_get_record_value': [False],
    'api_get_field_value': [False, 'name'],
    'api_get_short_value': [False],
    'api_get_translations': [False, 'name'],
    'api_search': ['ir.config_parameter'],
    'api_search_count': ['ir.config_parameter'],
}
USER_GROUPS = {
    'alien_portal': 'base.group_portal',
    'alien_internal': 'base.group_user',
    'alien_admin': 'base.group_system',
}


@tagged('post_install', '-at_install')
class TestAlienRemoteAccess(HttpCase):

    def setUp(self):
        super().setUp()
        self.users = {
            login: new_test_user(self.env, login=login, groups=group)
            for login, group in USER_GROUPS.items()
        }

    @staticmethod
    def _private_message(method):
        return (f"Private methods (such as '{ALIEN_MODEL}.{method}') "
                "cannot be called remotely.")

    def test_every_public_method_is_listed(self):
        declared = {
            name
            for cls in type(self.env[ALIEN_MODEL]).mro()
            if cls.__module__.startswith('odoo.addons.kw_api.')
            for name, value in vars(cls).items()
            if not name.startswith('_') and callable(value)
        }
        self.assertEqual(declared, set(ALIEN_CALLS))

    def _assert_json_refused(self, url, params, method):
        response = self.url_open(
            url,
            data=json.dumps({'params': params}),
            headers={'Content-Type': 'application/json'},
        ).json()
        self.assertIn('error', response)
        error = response['error']['data']
        self.assertEqual(error['name'], 'odoo.exceptions.AccessError')
        self.assertEqual(error['message'], self._private_message(method))

    def test_call_kw_is_refused(self):
        for login in USER_GROUPS:
            self.authenticate(login, login)
            for method, args in ALIEN_CALLS.items():
                with self.subTest(login=login, method=method):
                    self._assert_json_refused('/web/dataset/call_kw', {
                        'model': ALIEN_MODEL,
                        'method': method,
                        'args': [[], *args],
                        'kwargs': {},
                    }, method)

    def test_jsonrpc_execute_kw_is_refused(self):
        for login, user in self.users.items():
            for method, args in ALIEN_CALLS.items():
                with self.subTest(login=login, method=method):
                    self._assert_json_refused('/jsonrpc', {
                        'service': 'object',
                        'method': 'execute_kw',
                        'args': [
                            self.env.cr.dbname, user.id, login,
                            ALIEN_MODEL, method, [[], *args]],
                    }, method)

    def test_xmlrpc_execute_kw_is_refused(self):
        for login, user in self.users.items():
            for method, args in ALIEN_CALLS.items():
                with self.subTest(login=login, method=method):
                    with self.assertRaises(xmlrpclib.Fault) as fault:
                        self.xmlrpc_object.execute_kw(
                            self.env.cr.dbname, user.id, login,
                            ALIEN_MODEL, method, [[], *args])
                    self.assertEqual(
                        fault.exception.faultString,
                        self._private_message(method))
