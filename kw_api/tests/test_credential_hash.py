import json

from odoo.tests.common import TransactionCase, HttpCase, tagged

from odoo.addons.kw_api.tools import credential_hash


class TestCredentialHash(TransactionCase):

    def test_token_create_stores_hash(self):
        token = self.env['kw.api.token'].create({
            'user_id': self.env.user.id})
        self.assertEqual(len(token.name), 64)
        self.assertEqual(len(token.refresh_token), 64)

    def test_update_token_returns_plain_and_stores_hash(self):
        token = self.env['kw.api.token'].create({
            'user_id': self.env.user.id})
        plain = token.update_token(both=True)
        self.assertIn('name', plain)
        self.assertIn('refresh_token', plain)
        self.assertNotEqual(token.name, plain['name'])
        self.assertEqual(token.name, credential_hash(plain['name']))
        self.assertEqual(
            token.refresh_token, credential_hash(plain['refresh_token']))

    def test_update_token_requires_single_record(self):
        tokens = self.env['kw.api.token'].create([
            {'user_id': self.env.user.id},
            {'user_id': self.env.user.id}])
        with self.assertRaises(ValueError):
            tokens.update_token(both=True)

    def test_get_by_refresh_token(self):
        # env.user is OdooBot, which is archived: use an active user
        token = self.env['kw.api.token'].create({
            'user_id': self.env.ref('base.user_admin').id})
        plain = token.update_token(both=True)
        found = self.env['kw.api.token'].get_by_refresh_token(
            plain['refresh_token'])
        self.assertEqual(found, token)

    def test_record_value_uses_plain_overrides(self):
        token = self.env['kw.api.token'].create({
            'user_id': self.env.user.id})
        plain = token.update_token(both=True)
        value = token.kw_api_get_record_value(plain=plain)
        self.assertEqual(value['name'], plain['name'])
        self.assertEqual(value['refresh_token'], plain['refresh_token'])
        value_no_plain = token.kw_api_get_record_value()
        self.assertEqual(value_no_plain['name'], token.name)

    def test_api_key_stores_hash_and_preview(self):
        key = self.env['kw.api.key'].create({
            'name': 'test key', 'code': 'test_key',
            'is_ip_required': False})
        self.assertFalse(key.api_key_hash)
        self.assertFalse(key.api_key)
        key.action_generate_api_key()
        self.assertEqual(len(key.api_key_hash), 64)
        self.assertIn('...', key.api_key)

    def test_api_key_regenerate_returns_plain(self):
        key = self.env['kw.api.key'].create({
            'name': 'test key', 'code': 'test_key',
            'is_ip_required': False})
        old_hash = key.api_key_hash
        plain = key._generate_api_key()
        self.assertNotEqual(key.api_key_hash, old_hash)
        self.assertEqual(key.api_key_hash, credential_hash(plain))
        self.assertIn('...', key.api_key)


@tagged('-at_install', 'post_install')
class TestAuthWire(HttpCase):

    def setUp(self):
        super().setUp()
        self.env['ir.config_parameter'].sudo().set_param(
            'kw_api.kw_api_is_log_enabled', '0')
        self.password = 'Password123!'  # nosec B105
        self.user = self.env['res.users'].sudo().create({
            'name': 'API Wire User',
            'login': 'api_wire_user',
            'password': self.password,
        })

    def _post_json(self, url, payload):
        return self.url_open(
            url, data=json.dumps(payload),
            headers={'Content-Type': 'application/json'})

    def test_auth_token_roundtrip(self):
        resp = self._post_json('/kw_api/auth/token', {
            'login': 'api_wire_user', 'password': self.password})
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertIn('name', body)
        self.assertIn('refresh_token', body)

        stored = self.env['kw.api.token'].sudo().search(
            [('name', '=', credential_hash(body['name']))], limit=1)
        self.assertTrue(stored, 'plaintext from response must match by hash')
        self.assertEqual(stored.user_id, self.user)
        plain_stored = self.env['kw.api.token'].sudo().search_count(
            [('name', '=', body['name'])])
        self.assertEqual(plain_stored, 0, 'plaintext must not be stored')

        refresh = self._post_json('/kw_api/auth/token/refresh', {
            'refreshToken': body['refresh_token']})
        self.assertEqual(refresh.status_code, 200)
        refresh_body = refresh.json()
        self.assertIn('name', refresh_body)
        self.assertNotEqual(refresh_body['name'], body['name'])
        stored2 = self.env['kw.api.token'].sudo().search(
            [('name', '=', credential_hash(refresh_body['name']))], limit=1)
        self.assertTrue(stored2)

    def test_auth_wrong_password(self):
        resp = self._post_json('/kw_api/auth/token', {
            'login': 'api_wire_user', 'password': 'wrong'})  # nosec B105
        self.assertEqual(resp.status_code, 400)
