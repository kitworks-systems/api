import json
from unittest.mock import MagicMock, patch

from odoo.addons.base.models.res_users import ResUsers
from odoo.tests.common import HttpCase, TransactionCase, tagged


class TestLogSourceApiDefaults(TransactionCase):

    def test_log_source_api_default_rate_limit(self):
        source = self.env.ref('kw_api.log_source_api')
        self.assertEqual(source.rate_limit_per_minute, 60)


@tagged('-at_install', 'post_install')
class TestCryptContextDummyVerify(HttpCase):
    """auth_controller.kw_api_auth_token_post() must run a constant-time
    dummy passlib verification for a missing login/password, to avoid a
    login-existence timing oracle.

    NOTE: Odoo's own HttpCase/TransactionCase patch
    ``res.users._crypt_context`` (see odoo/tests/common.py) to return a
    *raw* passlib CryptContext for speed, bypassing the project's
    CryptContext wrapper entirely - so this test cannot rely on the
    wrapper's private ``__obj__`` being present. It instead patches
    ``_crypt_context`` itself to return a bare double exposing only
    ``dummy_verify`` (the same shape a raw passlib context has), matching
    what ``auth_controller`` falls back to when ``__obj__`` is absent, and
    asserts the dummy computation actually runs for a non-existing login.
    """

    def test_dummy_verify_is_called_for_missing_login(self):
        fake_crypt_context = MagicMock(spec=['dummy_verify'])
        with patch.object(
                ResUsers, '_crypt_context', return_value=fake_crypt_context):
            resp = self.url_open(
                '/kw_api/auth/token',
                data=json.dumps({
                    'login': 'no_such_dummy_verify_user',
                    'password': 'x'}),  # nosec B105
                headers={'Content-Type': 'application/json'})
        self.assertEqual(resp.status_code, 400)
        fake_crypt_context.dummy_verify.assert_called_once()


@tagged('-at_install', 'post_install')
class TestAuthCooldown(HttpCase):

    def setUp(self):
        super().setUp()
        self.password = 'Password123!'  # nosec B105
        self.user = self.env['res.users'].sudo().create({
            'name': 'Cooldown User',
            'login': 'cooldown_user',
            'password': self.password,
        })
        self.icp = self.env['ir.config_parameter'].sudo()
        self._reset_login_failures()
        self.addCleanup(self._reset_login_failures)

    def _reset_login_failures(self):
        failures = getattr(self.env.registry, '_login_failures', None)
        if failures is not None:
            failures.clear()

    def _post_json(self, url, payload):
        return self.url_open(
            url, data=json.dumps(payload),
            headers={'Content-Type': 'application/json'})

    def test_cooldown_applies_equally_to_existing_and_missing_login(self):
        self.icp.set_param('base.login_cooldown_after', '2')
        self.icp.set_param('base.login_cooldown_duration', '60')
        try:
            for dummy in range(2):
                resp = self._post_json('/kw_api/auth/token', {
                    'login': 'no_such_cooldown_user',
                    'password': 'x'})  # nosec B105
                self.assertEqual(resp.status_code, 400)
            with self.assertLogs(
                    'odoo.addons.base.models.res_users',
                    level='WARNING') as cap_missing:
                resp_missing = self._post_json('/kw_api/auth/token', {
                    'login': 'no_such_cooldown_user',
                    'password': 'x'})  # nosec B105
            self.assertEqual(resp_missing.status_code, 400)
            self.assertTrue(
                any('ignored' in message for message in cap_missing.output),
                'cooldown must trigger for a login that does not exist')
        finally:
            self.icp.set_param('base.login_cooldown_after', '5')
            self.icp.set_param('base.login_cooldown_duration', '60')
            self._reset_login_failures()

        self.icp.set_param('base.login_cooldown_after', '2')
        self.icp.set_param('base.login_cooldown_duration', '60')
        try:
            for dummy in range(2):
                resp = self._post_json('/kw_api/auth/token', {
                    'login': 'cooldown_user',
                    'password': 'wrong'})  # nosec B105
                self.assertEqual(resp.status_code, 400)
            with self.assertLogs(
                    'odoo.addons.base.models.res_users',
                    level='WARNING') as cap_existing:
                resp_existing = self._post_json('/kw_api/auth/token', {
                    'login': 'cooldown_user',
                    'password': 'wrong'})  # nosec B105
            self.assertEqual(resp_existing.status_code, 400)
            self.assertTrue(
                any('ignored' in message for message in cap_existing.output),
                'cooldown must trigger for an existing login the same way '
                'as for a missing one')
        finally:
            self.icp.set_param('base.login_cooldown_after', '5')
            self.icp.set_param('base.login_cooldown_duration', '60')
            self._reset_login_failures()
