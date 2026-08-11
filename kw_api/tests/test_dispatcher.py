import json
from unittest.mock import Mock, patch

from odoo.http import request
from odoo.tests.common import HttpCase, TransactionCase, tagged

from odoo.addons.kw_api.core.context import KwApiContext
from odoo.addons.kw_api.core.exceptions import KwApiError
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

    def test_early_error_survives_post_dispatch_params_consumer(self):
        """Regression test for the dispatcher.params-before-early-error fix.

        odoo's global ``ir.http._post_dispatch`` hook chain runs on every
        request, including early-error ones; some addons hook into it and
        read ``request.params`` unconditionally (e.g. utm's
        ``IrHttp._set_utm``, see ``odoo/addons/utm/models/ir_http.py``).
        kw_api depends only on base/mail/kw_mixin/generic_mixin/
        kw_http_request_log, none of which pull in utm nor is utm
        auto_install, so a plain ``if not utm installed: skipTest`` never
        actually runs in CI. Simulate the exact mechanism instead --a
        post-dispatch consumer reading ``request.params``-- without
        depending on utm being installed, so this always executes.
        """
        ir_http_cls = type(self.env['ir.http'])
        original_post_dispatch = ir_http_cls._post_dispatch
        probe_calls = []

        def fake_post_dispatch(response):
            # mirrors utm.ir_http.IrHttp._set_utm(): looks up a key in
            # request.params on every dispatched response, early-error
            # ones included
            probe_calls.append('url_param' in request.params)
            return original_post_dispatch(response)

        with patch.object(ir_http_cls, '_post_dispatch', fake_post_dispatch):
            resp = self.opener.delete(
                self.base_url() + '/kw_api/auth/token', timeout=20)
        self.assertEqual(
            resp.status_code, 401,
            'a post-dispatch consumer reading request.params must not '
            'turn a clean early-error response into an unhandled 500')
        body = resp.json()
        self.assertEqual(body.get('code'), 'auth_error')
        # the probe itself must have run to completion without
        # raising (that's the whole point: request.params exists and
        # is a real dict on the early-error path, so the 'in' lookup
        # succeeds); the request has no 'url_param' key, so the
        # lookup itself resolves to False
        self.assertEqual(probe_calls, [False])

    def test_form_encoded_body_not_lost(self):
        resp = self.url_open(
            '/kw_api/auth/token',
            data={'login': 'dispatcher_user', 'password': self.password})
        self.assertEqual(resp.status_code, 400)
        body = resp.json()
        self.assertEqual(
            body['error'].get('code'), 'request_error',
            'form-urlencoded body must reach parse_body() as raw text, '
            'not be silently emptied by get_http_params()')

    def test_multipart_body_not_lost(self):
        resp = self.url_open(
            '/kw_api/auth/token',
            data={'login': 'dispatcher_user'},
            files={'dummy': ('f.txt', b'file content')})
        self.assertEqual(resp.status_code, 400)
        body = resp.json()
        self.assertEqual(
            body['error'].get('code'), 'request_error',
            'multipart body must reach parse_body() as raw text, '
            'not be silently emptied by get_http_params()')


@tagged('-at_install', 'post_install')
class TestKwApiContentLengthGate(TransactionCase):
    """Unit tests for KwApiContext.check_content_length(): the gate must
    reject an oversized declared body based on the Content-Length header
    alone, without ever touching the request stream/body.
    """

    def _make_ctx(self, content_length, max_content_length):
        httprequest = Mock()
        httprequest.content_length = content_length
        httprequest.max_content_length = max_content_length
        httprequest.get_data.side_effect = AssertionError(
            'body must not be read before the content-length gate')
        httprequest.stream.read.side_effect = AssertionError(
            'body stream must not be read before the content-length gate')
        ctx = KwApiContext.__new__(KwApiContext)
        ctx.request = Mock(httprequest=httprequest)
        return ctx, httprequest

    def test_oversized_content_length_rejected_without_reading_body(self):
        ctx, httprequest = self._make_ctx(
            content_length=200 * 1024 * 1024,
            max_content_length=128 * 1024 * 1024)
        with self.assertRaises(KwApiError) as cm:
            ctx.check_content_length()
        self.assertEqual(cm.exception.http_status, 413)
        httprequest.get_data.assert_not_called()
        httprequest.stream.read.assert_not_called()

    def test_content_length_within_limit_is_accepted(self):
        ctx, httprequest = self._make_ctx(
            content_length=1024, max_content_length=128 * 1024 * 1024)
        ctx.check_content_length()
        httprequest.get_data.assert_not_called()
        httprequest.stream.read.assert_not_called()
