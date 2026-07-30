from odoo.tests.common import HttpCase, tagged


@tagged('-at_install', 'post_install')
class TestBodyTruncationBeforeAuth(HttpCase):

    def setUp(self):
        super().setUp()
        self.source = self.env.ref('kw_api.log_source_attachment')
        self.icp = self.env['ir.config_parameter'].sudo()

    def test_large_body_truncated_before_auth_failure(self):
        self.source.sudo().write({'body_text_log_limit': 1})
        self.icp.set_param('kw_api.kw_api_key_attachment_required', 'True')
        try:
            big_body = 'A' * 5000
            resp = self.url_open(
                '/kw_api/attachment', data=big_body,
                headers={'Content-Type': 'text/plain'})
            self.assertEqual(
                resp.status_code, 401,
                'request must be rejected for missing api-key, i.e. '
                'logging happened before authentication was resolved')
            log = self.env['kw.http.request.log'].sudo().search(
                [('log_source_id', '=', self.source.id)],
                order='id DESC', limit=1)
            self.assertTrue(log, 'request must still be logged pre-auth')
            self.assertLessEqual(
                len(log.request_body or ''), 1024,
                'request_body must be capped to body_text_log_limit KB '
                'even for a request that fails authentication')
        finally:
            self.icp.set_param(
                'kw_api.kw_api_key_attachment_required', 'False')

    def test_small_body_not_truncated(self):
        self.source.sudo().write({'body_text_log_limit': 100})
        small_body = 'hello world'
        self.icp.set_param('kw_api.kw_api_key_attachment_required', 'False')
        self.url_open(
            '/kw_api/attachment', data=small_body,
            headers={'Content-Type': 'text/plain'})
        log = self.env['kw.http.request.log'].sudo().search(
            [('log_source_id', '=', self.source.id)],
            order='id DESC', limit=1)
        self.assertTrue(log)
        self.assertIn(small_body, log.request_body or '')
