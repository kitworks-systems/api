from datetime import timedelta

from odoo import fields
from odoo.tests.common import TransactionCase


class TestErrorAlerts(TransactionCase):

    def setUp(self):
        super().setUp()
        self.user = self.env['res.users'].sudo().create({
            'name': 'Alert User',
            'login': 'alert_user',
            'email': 'alert@example.com',
        })
        self.source = self.env.ref('kw_api.log_source_api')
        self.source.sudo().write({
            'alert_on_error': True,
            'alert_min_code': 500,
            'alert_user_ids': [(6, 0, [self.user.id])],
        })
        self.log = self.env['kw.http.request.log'].sudo().create({
            'name': 'http://localhost/kw_api/test',
            'method': 'POST',
            'log_source_id': self.source.id,
        })

    def _mail_count(self):
        return self.env['mail.mail'].sudo().search_count(
            [('email_to', 'like', 'alert@example.com')])

    def _new_log(self):
        return self.env['kw.http.request.log'].sudo().create({
            'name': 'http://localhost/kw_api/test',
            'method': 'POST',
            'log_source_id': self.source.id,
        })

    def test_alert_sent_on_error_code(self):
        before = self._mail_count()
        self.log.write({'code': '500', 'error': 'boom'})
        self.assertEqual(self._mail_count(), before + 1)
        mail = self.env['mail.mail'].sudo().search(
            [('email_to', 'like', 'alert@example.com')],
            order='id DESC', limit=1)
        self.assertIn('500', mail.subject)
        self.assertIn('boom', mail.body_html)

    def test_no_alert_below_threshold(self):
        before = self._mail_count()
        self.log.write({'code': '404'})
        self.assertEqual(self._mail_count(), before)

    def test_no_alert_when_disabled(self):
        self.source.sudo().alert_on_error = False
        before = self._mail_count()
        self.log.write({'code': '500'})
        self.assertEqual(self._mail_count(), before)


class TestErrorAlertThrottle(TransactionCase):

    def setUp(self):
        super().setUp()
        self.user = self.env['res.users'].sudo().create({
            'name': 'Throttle Alert User',
            'login': 'throttle_alert_user',
            'email': 'throttle_alert@example.com',
        })
        self.source = self.env.ref('kw_api.log_source_api')
        self.source.sudo().write({
            'alert_on_error': True,
            'alert_min_code': 500,
            'alert_throttle_minutes': 15,
            'alert_user_ids': [(6, 0, [self.user.id])],
            'alert_last_sent': False,
        })

    def _mail_count(self):
        return self.env['mail.mail'].sudo().search_count(
            [('email_to', 'like', 'throttle_alert@example.com')])

    def _new_log(self):
        return self.env['kw.http.request.log'].sudo().create({
            'name': 'http://localhost/kw_api/test',
            'method': 'POST',
            'log_source_id': self.source.id,
        })

    def test_alert_not_resent_within_throttle_window(self):
        before = self._mail_count()
        self._new_log().write({'code': '500', 'error': 'first'})
        self.assertEqual(self._mail_count(), before + 1)
        self.assertTrue(self.source.alert_last_sent)

        for dummy in range(3):
            self._new_log().write({'code': '500', 'error': 'repeat'})
        self.assertEqual(
            self._mail_count(), before + 1,
            'no additional alert must be sent within the throttle window')

    def test_alert_resent_after_throttle_window_elapses(self):
        before = self._mail_count()
        self._new_log().write({'code': '500', 'error': 'first'})
        self.assertEqual(self._mail_count(), before + 1)

        self.source.sudo().alert_last_sent = fields.Datetime.now() \
            - timedelta(minutes=self.source.alert_throttle_minutes + 1)
        self._new_log().write({'code': '500', 'error': 'second'})
        self.assertEqual(
            self._mail_count(), before + 2,
            'a new alert must be sent once the throttle window has '
            'elapsed since the previous one')

    def test_no_throttling_when_disabled(self):
        self.source.sudo().alert_throttle_minutes = 0
        before = self._mail_count()
        self._new_log().write({'code': '500', 'error': 'first'})
        self._new_log().write({'code': '500', 'error': 'second'})
        self.assertEqual(
            self._mail_count(), before + 2,
            'alert_throttle_minutes = 0 must disable throttling entirely')
