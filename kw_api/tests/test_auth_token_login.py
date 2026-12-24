import json
from unittest.mock import patch

from odoo.tests.common import HttpCase, tagged


@tagged('-at_install', 'post_install')
class TestAuthTokenLogin(HttpCase):
    """Token login follows the core rules for non-interactive access:
    a user limited to API keys (e.g. 2FA enabled with auth_totp) gets no
    token for a password, only for an Odoo API key; and failures do not
    reveal whether a login exists."""
    def setUp(self):
        super().setUp()
        self.env['ir.config_parameter'].sudo().set_param(
            'kw_api.kw_api_is_log_enabled', '0')
        self.password = 'Password123!'  # nosec B105
        self.user = self.env['res.users'].sudo().create({
            'name': 'API Login User',
            'login': 'api_login_user',
            'password': self.password,
        })
        self._reset_login_failures()
        self.addCleanup(self._reset_login_failures)

    def _reset_login_failures(self):
        failures = getattr(self.env.registry, '_login_failures', None)
        if failures is not None:
            failures.clear()

    def _api_keys_only(self):
        return patch.object(
            type(self.env['res.users']), '_rpc_api_keys_only',
            return_value=True)

    def _issue_token(self, login, password):
        return self.url_open(
            '/kw_api/auth/token',
            data=json.dumps({'login': login, 'password': password}),
            headers={'Content-Type': 'application/json'})

    def test_api_keys_only_user_refused_password(self):
        with self._api_keys_only():
            resp = self._issue_token('api_login_user', self.password)
        self.assertEqual(resp.status_code, 400, resp.text)
        self.assertEqual(resp.json()['error']['code'], 'auth_error')
        self.assertFalse(self.env['kw.api.token'].sudo().search(
            [('user_id', '=', self.user.id)]))

    def test_api_keys_only_user_accepted_with_api_key(self):
        key = self.env['res.users.apikeys'].with_user(
            self.user).sudo()._generate(None, 'kw_api test', None)
        with self._api_keys_only():
            resp = self._issue_token('api_login_user', key)
        self.assertEqual(resp.status_code, 200, resp.text)

    def test_unknown_login_and_wrong_password_look_the_same(self):
        unknown = self._issue_token('no_such_api_login_user', 'x')
        wrong = self._issue_token('api_login_user', 'x')
        self.assertEqual(unknown.status_code, 400, unknown.text)
        self.assertEqual(wrong.status_code, unknown.status_code)
        self.assertEqual(wrong.json(), unknown.json())
