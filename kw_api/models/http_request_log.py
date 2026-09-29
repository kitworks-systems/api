from datetime import timedelta

from odoo import fields, models
from odoo.tools import html_escape


class HTTPRequestLog(models.Model):
    _inherit = 'kw.http.request.log'

    login = fields.Char(
        index=True, )
    ip = fields.Char(
        index=True, )

    def write(self, vals):
        res = super().write(vals)
        if vals.get('code'):
            self._kw_api_send_error_alert(vals['code'])
        return res

    def _kw_api_send_error_alert(self, code):
        try:
            code = int(code)
        except (TypeError, ValueError):
            return
        now = fields.Datetime.now()
        for log in self:
            source = log.log_source_id.sudo()
            if not source.alert_on_error:
                continue
            if code < (source.alert_min_code or 500):
                continue
            # kw: 1 alert per window per source, add digest if needed
            throttle = source.alert_throttle_minutes
            if throttle and source.alert_last_sent and now - \
                    source.alert_last_sent < timedelta(minutes=throttle):
                continue
            emails = [e for e in source.alert_user_ids.mapped('email') if e]
            if not emails:
                continue
            source.alert_last_sent = now
            self.env['mail.mail'].sudo().create({
                'subject': 'API error %s: %s %s' % (
                    code, log.method or '', log.name or ''),
                'email_to': ','.join(emails),
                'auto_delete': True,
                'body_html': (
                    '<p>Log source: %s</p>'
                    '<p>Request: %s %s</p>'
                    '<p>Code: %s</p>'
                    '<p>Login: %s, IP: %s</p>'
                    '<pre>%s</pre>' % (
                        html_escape(source.name or ''),
                        html_escape(log.method or ''),
                        html_escape(log.name or ''),
                        code,
                        html_escape(log.login or ''),
                        html_escape(log.ip or ''),
                        html_escape(log.error or ''))),
            })
