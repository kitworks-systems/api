from datetime import timedelta

from odoo.tests.common import TransactionCase, HttpCase, tagged


@tagged('-at_install', 'post_install')
class TestKwApiLogProcessTimeUnit(TransactionCase):

    def test_log_process_time_computation(self):
        source = self.env.ref('kw_api.log_source_api')
        log = self.env['kw.http.request.log'].sudo().create({
            'method': 'POST',
            'name': '/kw_api/test/log_time',
            'headers': '{}',
            'request_body': '{}',
            'log_source_id': source.id,
        })
        self.assertFalse(log.process_time)
        self.assertEqual(log.log_process_time, 0)
        log.write({
            'process_time': log.create_date + timedelta(seconds=2), })
        self.assertEqual(log.log_process_time, 2)


@tagged('-at_install', 'post_install')
class TestKwApiLogProcessTimeHTTP(HttpCase):

    def _post_broken_json(self, url, broken):
        return self.url_open(
            url,
            data=broken.encode('utf-8'),
            headers={'Content-Type': 'application/json'},
        )

    def test_broken_json_logged_with_process_time(self):
        source = self.env.ref('kw_api.log_source_api')
        response = self._post_broken_json(
            '/kw_api/auth/token', '{"login":"x","password":"y'
        )
        self.assertEqual(response.status_code, 400)

        log = self.env['kw.http.request.log'].sudo().search(
            [('log_source_id', '=', source.id)], order='id desc', limit=1)
        self.assertTrue(log, 'kw.http.request.log was not created')
        self.assertEqual(log.code, '400')
        self.assertTrue(log.process_time, 'process_time must be set')
        self.assertIsInstance(log.log_process_time, int)
        self.assertGreaterEqual(log.log_process_time, 0)
