import json

from odoo.tests.common import HttpCase, tagged

from odoo.addons.kw_api.tools import credential_hash


@tagged('-at_install', 'post_install')
class TestKwApiDispatcher(HttpCase):

    def setUp(self):
        super().setUp()
        self.password = 'Password123!'  # nosec B105
        self.user = self.env['res.users'].sudo().create({
            'name': 'Dispatcher User',
            'login': 'dispatcher_user',
            'password': self.password,
        })
        self.source = self.env.ref('kw_api.log_source_api')

    def _post_json(self, url, payload, headers=None):
        all_headers = {'Content-Type': 'application/json'}
        if headers:
            all_headers.update(headers)
        return self.url_open(
            url, data=json.dumps(payload), headers=all_headers)

    def _obtain_token(self):
        resp = self._post_json('/kw_api/auth/token', {
            'login': 'dispatcher_user', 'password': self.password})
        self.assertEqual(resp.status_code, 200)
        return resp.json()

    def test_token_route_without_token_401(self):
        resp = self.opener.delete(
            self.base_url() + '/kw_api/auth/token', timeout=20)
        self.assertEqual(resp.status_code, 401)
        body = resp.json()
        self.assertEqual(body.get('code'), 'auth_error')
        self.assertIn('message', body)

    def test_token_route_with_bearer_token(self):
        token = self._obtain_token()
        resp = self.opener.delete(
            self.base_url() + '/kw_api/auth/token', timeout=20,
            headers={'Authorization': 'Bearer %s' % token['name']})
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual(body.get('message'),
                         'Token has been successfully deleted')

    def test_token_route_with_legacy_header(self):
        token = self._obtain_token()
        resp = self.opener.delete(
            self.base_url() + '/kw_api/auth/token', timeout=20,
            headers={'Access-Token': token['name']})
        self.assertEqual(resp.status_code, 200)

    def test_request_is_logged_with_login_and_process_time(self):
        token = self._obtain_token()
        log = self.env['kw.http.request.log'].sudo().search(
            [('log_source_id', '=', self.source.id),
             ('name', 'like', '/kw_api/auth/token')],
            order='id DESC', limit=1)
        self.assertTrue(log)
        self.assertEqual(log.code, '200')
        self.assertTrue(log.process_time)
        self.assertNotIn(token['name'], log.response_body or '',
                         'plaintext token must not be stored in log')
        self.assertNotIn(self.password, log.request_body or '',
                         'plaintext password must not be stored in log')

    def test_request_ip_logged(self):
        self._obtain_token()
        log = self.env['kw.http.request.log'].sudo().search(
            [('log_source_id', '=', self.source.id),
             ('name', 'like', '/kw_api/auth/token')],
            order='id DESC', limit=1)
        self.assertTrue(log)
        self.assertEqual(log.ip, '127.0.0.1')

    def test_legacy_body_params_detected(self):
        with self.assertLogs(
                'odoo.addons.kw_api.core.context', level='WARNING') as cap:
            resp = self._post_json('/kw_api/auth/token', {
                'login': 'dispatcher_user', 'password': self.password,
                'params': {'a': 1}})
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(
            any('body params' in message for message in cap.output))

    def test_sensitive_headers_masked_in_log(self):
        token = self._obtain_token()
        self.opener.delete(
            self.base_url() + '/kw_api/auth/token', timeout=20,
            headers={'Authorization': 'Bearer %s' % token['name']})
        log = self.env['kw.http.request.log'].sudo().search(
            [('log_source_id', '=', self.source.id),
             ('method', '=', 'DELETE')],
            order='id DESC', limit=1)
        self.assertTrue(log)
        self.assertNotIn(token['name'], log.headers or '',
                         'plaintext token must not be stored in log headers')

    def test_legacy_header_rejected_when_disabled(self):
        token = self._obtain_token()
        self.env['ir.config_parameter'].sudo().set_param(
            'kw_api.accept_legacy_headers', 'False')
        try:
            resp = self.opener.delete(
                self.base_url() + '/kw_api/auth/token', timeout=20,
                headers={'Access-Token': token['name']})
            self.assertEqual(resp.status_code, 401)
        finally:
            self.env['ir.config_parameter'].sudo().set_param(
                'kw_api.accept_legacy_headers', 'True')

    def test_settings_store_explicit_legacy_headers_value(self):
        settings = self.env['res.config.settings'].sudo().create({
            'kw_api_accept_legacy_headers': False})
        settings.set_values()
        self.assertEqual(
            self.env['ir.config_parameter'].sudo().get_param(
                'kw_api.accept_legacy_headers'), 'False')
        settings = self.env['res.config.settings'].sudo().create({
            'kw_api_accept_legacy_headers': True})
        settings.set_values()
        self.assertEqual(
            self.env['ir.config_parameter'].sudo().get_param(
                'kw_api.accept_legacy_headers'), 'True')

    def test_masked_header_does_not_leak_prefix(self):
        token = self._obtain_token()
        self.opener.delete(
            self.base_url() + '/kw_api/auth/token', timeout=20,
            headers={'Access-Token': token['name']})
        log = self.env['kw.http.request.log'].sudo().search(
            [('log_source_id', '=', self.source.id),
             ('method', '=', 'DELETE')],
            order='id DESC', limit=1)
        self.assertTrue(log)
        self.assertNotIn(token['name'][:8], log.headers or '',
                         'credential prefix must not be stored in log')

    def test_auth_error_message_uniform(self):
        wrong_login = self._post_json('/kw_api/auth/token', {
            'login': 'no_such_user', 'password': 'x'})  # nosec B105
        wrong_password = self._post_json('/kw_api/auth/token', {
            'login': 'dispatcher_user', 'password': 'wrong'})  # nosec B105
        self.assertEqual(wrong_login.status_code, 400)
        self.assertEqual(wrong_password.status_code, 400)
        self.assertEqual(wrong_login.json(), wrong_password.json())

    def test_error_response_shape_and_log(self):
        resp = self._post_json('/kw_api/auth/token', {
            'login': 'dispatcher_user', 'password': 'wrong'})  # nosec B105
        self.assertEqual(resp.status_code, 400)
        body = resp.json()
        self.assertIn('error', body)
        self.assertEqual(body['error'].get('code'), 'auth_error')
        log = self.env['kw.http.request.log'].sudo().search(
            [('log_source_id', '=', self.source.id)],
            order='id DESC', limit=1)
        self.assertEqual(log.code, '400')

    def test_invalid_json_400(self):
        resp = self.url_open(
            '/kw_api/auth/token', data='{broken json',
            headers={'Content-Type': 'application/json'})
        self.assertEqual(resp.status_code, 400)
        body = resp.json()
        self.assertEqual(body['error'].get('code'), 'request_error')

    def test_foreign_routes_not_hijacked(self):
        resp = self.url_open('/web/login')
        self.assertEqual(resp.status_code, 200)
        self.assertIn('text/html', resp.headers.get('Content-Type', ''))

    def test_expired_token_rejected(self):
        token = self._obtain_token()
        rec = self.env['kw.api.token'].sudo().search(
            [('name', '=', credential_hash(token['name']))], limit=1)
        rec.expire_date = '2000-01-01 00:00:00'
        resp = self.opener.delete(
            self.base_url() + '/kw_api/auth/token', timeout=20,
            headers={'Authorization': 'Bearer %s' % token['name']})
        self.assertEqual(resp.status_code, 401)

    def test_rate_limit_by_ip(self):
        self.source.sudo().rate_limit_per_minute = 2
        try:
            statuses = []
            for dummy in range(4):
                resp = self._post_json('/kw_api/auth/token', {
                    'login': 'dispatcher_user',
                    'password': self.password})
                statuses.append(resp.status_code)
            self.assertIn(429, statuses)
            limited = self._post_json('/kw_api/auth/token', {
                'login': 'dispatcher_user', 'password': self.password})
            self.assertEqual(limited.status_code, 429)
            self.assertEqual(limited.headers.get('Retry-After'), '60')
            self.assertEqual(
                limited.json()['error']['code'], 'rate_limit')
        finally:
            self.source.sudo().rate_limit_per_minute = 0

    def test_log_disabled_source_skips_logging(self):
        self.source.sudo().is_log_enabled = False
        try:
            before = self.env['kw.http.request.log'].sudo().search_count(
                [('log_source_id', '=', self.source.id)])
            self._obtain_token()
            after = self.env['kw.http.request.log'].sudo().search_count(
                [('log_source_id', '=', self.source.id)])
            self.assertEqual(before, after)
        finally:
            self.source.sudo().is_log_enabled = True
