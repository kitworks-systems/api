import json

from odoo.tests.common import HttpCase, tagged


@tagged('-at_install', 'post_install')
class TestTokenInactiveUser(HttpCase):
    """API tokens do not outlive the user: tokens of an archived user are
    neither accepted nor refreshed, and they are revoked when the user is
    archived or changes the password."""
    def setUp(self):
        super().setUp()
        self.env['ir.config_parameter'].sudo().set_param(
            'kw_api.kw_api_is_log_enabled', '0')
        self.user = self.env['res.users'].sudo().create({
            'name': 'API Token User',
            'login': 'api_token_user',
            'password': 'Password123!',  # nosec B105
        })
        self.token = self.env['kw.api.token'].sudo().create(
            {'user_id': self.user.id})
        self.plain = self.token.update_token(both=True)

    def _archive_bypassing_orm(self):
        # e.g. archived by SQL or before this fix: the token stays in db
        self.env.cr.execute(
            'UPDATE res_users SET active = FALSE WHERE id = %s',
            (self.user.id,))
        self.env.invalidate_all()

    def _delete_token(self):
        return self.opener.delete(
            self.base_url() + '/kw_api/auth/token',
            headers={'Authorization': 'Bearer %s' % self.plain['name']},
            timeout=12)

    def _refresh(self):
        return self.url_open(
            '/kw_api/auth/token/refresh',
            data=json.dumps({'refreshToken': self.plain['refresh_token']}),
            headers={'Content-Type': 'application/json'})

    def test_active_user_token_accepted(self):
        resp = self._delete_token()
        self.assertEqual(resp.status_code, 200, resp.text)

    def test_archived_user_token_rejected(self):
        self._archive_bypassing_orm()
        resp = self._delete_token()
        self.assertEqual(resp.status_code, 401, resp.text)

    def test_archived_user_token_not_refreshed(self):
        self._archive_bypassing_orm()
        resp = self._refresh()
        self.assertEqual(resp.status_code, 400, resp.text)
        self.assertEqual(resp.json()['error']['code'], 'auth_error')

    def test_tokens_revoked_on_archive(self):
        self.user.write({'active': False})
        self.assertFalse(self.token.exists())

    def test_tokens_revoked_on_password_change(self):
        self.user.write({'password': 'NewPassword456!'})  # nosec B105
        self.assertFalse(self.token.exists())

    def test_tokens_kept_on_other_changes(self):
        self.user.write({'name': 'Renamed API Token User'})
        self.assertTrue(self.token.exists())
