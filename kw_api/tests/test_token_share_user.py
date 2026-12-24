import json

from odoo.tests.common import HttpCase, tagged


@tagged('-at_install', 'post_install')
class TestTokenShareUser(HttpCase):
    """Portal/public (share) users get no API token: issuing answers like
    a wrong password, and a token that already exists for such a user is
    neither accepted nor refreshed."""
    def setUp(self):
        super().setUp()
        self.env['ir.config_parameter'].sudo().set_param(
            'kw_api.kw_api_is_log_enabled', '0')
        self.password = 'Password123!'  # nosec B105
        Users = self.env['res.users'].sudo()
        self.portal_user = Users.create({
            'name': 'API Portal User',
            'login': 'api_portal_user',
            'password': self.password,
            'groups_id': [(6, 0, [self.env.ref('base.group_portal').id])],
        })
        self.internal_user = Users.create({
            'name': 'API Internal User',
            'login': 'api_internal_user',
            'password': self.password,
        })

    def _post_json(self, url, payload):
        return self.url_open(
            url, data=json.dumps(payload),
            headers={'Content-Type': 'application/json'})

    def _issue_token(self, login):
        return self._post_json('/kw_api/auth/token', {
            'login': login, 'password': self.password})

    def _existing_token(self, user):
        token = self.env['kw.api.token'].sudo().create({'user_id': user.id})
        return token.update_token(both=True)

    def test_portal_user_gets_no_token(self):
        self.assertTrue(self.portal_user.share)
        resp = self._issue_token('api_portal_user')
        self.assertEqual(resp.status_code, 400, resp.text)
        self.assertEqual(resp.json()['error']['code'], 'auth_error')
        self.assertFalse(self.env['kw.api.token'].sudo().search(
            [('user_id', '=', self.portal_user.id)]))

    def test_internal_user_gets_token(self):
        resp = self._issue_token('api_internal_user')
        self.assertEqual(resp.status_code, 200, resp.text)

    def test_existing_portal_token_rejected(self):
        plain = self._existing_token(self.portal_user)
        resp = self.opener.delete(
            self.base_url() + '/kw_api/auth/token',
            headers={'Authorization': 'Bearer %s' % plain['name']},
            timeout=12)
        self.assertEqual(resp.status_code, 401, resp.text)

    def test_existing_internal_token_accepted(self):
        plain = self._existing_token(self.internal_user)
        resp = self.opener.delete(
            self.base_url() + '/kw_api/auth/token',
            headers={'Authorization': 'Bearer %s' % plain['name']},
            timeout=12)
        self.assertEqual(resp.status_code, 200, resp.text)

    def test_existing_portal_token_not_refreshed(self):
        """The same refresh token works once the user is internal, so
        it was refused because of the portal user, not as unknown."""
        plain = self._existing_token(self.portal_user)
        payload = {'refreshToken': plain['refresh_token']}
        resp = self._post_json('/kw_api/auth/token/refresh', payload)
        self.assertEqual(resp.status_code, 400, resp.text)
        self.assertEqual(resp.json()['error']['code'], 'auth_error')
        self.portal_user.groups_id = self.env.ref('base.group_user')
        self.assertFalse(self.portal_user.share)
        resp = self._post_json('/kw_api/auth/token/refresh', payload)
        self.assertEqual(resp.status_code, 200, resp.text)
