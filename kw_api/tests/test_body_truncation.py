import base64
from unittest.mock import patch

from odoo.http import Response
from odoo.tests.common import HttpCase, tagged

from odoo.addons.kw_api.core.context import BODY_NOT_STORED
from odoo.addons.kw_api.core.response import KwApiResponse

BINARY_CONTENT = b'\x89PNG\r\n\x00\x00binary part\x00\xff'


@tagged('-at_install', 'post_install')
class TestRequestBodyLogging(HttpCase):
    """The request body is logged only for a request that passed the
    access checks, capped to body_text_log_limit; a rejected request
    keeps a placeholder instead of its body."""
    def setUp(self):
        super().setUp()
        self.source = self.env.ref('kw_api.log_source_attachment')
        self.key = self.env['kw.api.key'].sudo().create({
            'name': 'body log key', 'code': 'body_log_key',
            'is_ip_required': False})
        self.api_key = self.key._generate_api_key()

    def _post(self, body, api_key=None, query=''):
        headers = {'Content-Type': 'text/plain'}
        if api_key:
            headers['Authorization'] = 'Bearer %s' % api_key
        return self.url_open(
            '/kw_api/attachment' + query, data=body, headers=headers)

    def _post_binary(self):
        return self.url_open(
            '/kw_api/attachment',
            files={'file': ('binary.bin', BINARY_CONTENT)},
            headers={'Authorization': 'Bearer %s' % self.api_key})

    def _get_with_body(self, body):
        attachment = self.env['ir.attachment'].sudo().create({
            'name': 'body.txt', 'datas': base64.b64encode(b'content')})
        return self.opener.get(
            '%s/kw_api/attachment/%s' % (self.base_url(), attachment.id),
            data=body, headers={'Content-Type': 'text/plain'}, timeout=12)

    def _last_log(self):
        return self.env['kw.http.request.log'].sudo().search(
            [('log_source_id', '=', self.source.id)],
            order='id DESC', limit=1)

    def test_body_not_stored_when_auth_fails(self):
        resp = self._post('A' * 5000)
        self.assertEqual(resp.status_code, 401, resp.text)
        log = self._last_log()
        self.assertTrue(log, 'request must still be logged pre-auth')
        self.assertEqual(log.code, '401')
        self.assertEqual(log.request_body, BODY_NOT_STORED)

    def test_large_body_truncated_after_auth(self):
        self.source.sudo().write({'body_text_log_limit': 1})
        resp = self._post('A' * 5000, api_key=self.api_key)
        self.assertNotEqual(resp.status_code, 401, resp.text)
        log = self._last_log()
        # a body as big as the limit goes to request_body_file
        # (kw_http_request_log), the text field is then empty
        body = log.request_body or base64.b64decode(
            log.request_body_file or b'').decode()
        self.assertTrue(body)
        self.assertNotEqual(body, BODY_NOT_STORED)
        self.assertLessEqual(
            len(body), 1024,
            'request_body must be capped to body_text_log_limit KB')

    def test_small_body_stored_after_auth(self):
        self.source.sudo().write({'body_text_log_limit': 100})
        self._post('hello world', api_key=self.api_key)
        self.assertIn('hello world', self._last_log().request_body or '')

    def test_body_with_nul_logged_and_attachment_unchanged(self):
        """PostgreSQL refuses text with NUL characters: they must not
        cost the log row its result, nor change the uploaded file."""
        resp = self._post_binary()
        self.assertEqual(resp.status_code, 200, resp.text)
        attachment = self.env['ir.attachment'].sudo().search(
            [('name', '=', 'binary.bin')], order='id DESC', limit=1)
        self.assertEqual(attachment.raw, BINARY_CONTENT)
        log = self._last_log()
        self.assertEqual(log.code, '200')
        self.assertIn('binary.bin', log.response_body or '')
        self.assertTrue(log.process_time)
        self.assertNotEqual(log.request_body, BODY_NOT_STORED)
        self.assertIn('binary part', log.request_body or '')

    def test_response_body_with_nul_logged(self):
        def text_response(response, data, status=200):
            return Response('text a\x00b', status=status)

        with patch.object(KwApiResponse, 'ok', text_response):
            resp = self._post_binary()
        self.assertEqual(resp.status_code, 200, resp.text)
        self.assertEqual(resp.content, b'text a\x00b')
        log = self._last_log()
        self.assertEqual(log.code, '200')
        self.assertEqual(log.response_body, 'text ab')
        self.assertTrue(log.process_time)

    def test_body_not_stored_when_refused_before_key_check(self):
        """A reserved query parameter is refused by the dispatcher,
        before the controller checks the API key."""
        resp = self._post('anonymous body', query='?limit=1')
        self.assertEqual(resp.status_code, 400, resp.text)
        log = self._last_log()
        self.assertEqual(log.code, '400')
        self.assertEqual(log.request_body, BODY_NOT_STORED)

    def test_body_not_stored_over_key_rate_limit(self):
        self.key.rate_limit_per_minute = 1
        self._post('first body', api_key=self.api_key)
        resp = self._post('second body', api_key=self.api_key)
        self.assertEqual(resp.status_code, 429, resp.text)
        log = self._last_log()
        self.assertEqual(log.code, '429')
        self.assertEqual(log.request_body, BODY_NOT_STORED)

    def test_read_body_stored_only_with_public_access(self):
        icp = self.env['ir.config_parameter'].sudo()
        for public, status, stored in (
                ('False', 401, BODY_NOT_STORED),
                ('True', 200, 'read body')):
            with self.subTest(public=public):
                icp.set_param('kw_api.kw_api_attachment_public', public)
                resp = self._get_with_body('read body')
                self.assertEqual(resp.status_code, status, resp.text)
                self.assertEqual(self._last_log().request_body, stored)
