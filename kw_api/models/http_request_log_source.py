from odoo import models, fields


class HTTPRequestLogSource(models.Model):
    _inherit = 'kw.http.request.log.source'

    alert_on_error = fields.Boolean(
        help='Send an email to the alert recipients when a request is '
             'logged with a response code above the threshold.')
    alert_min_code = fields.Integer(
        default=500, )
    alert_user_ids = fields.Many2many(
        comodel_name='res.users',
        string='Alert recipients', )
    alert_throttle_minutes = fields.Integer(
        default=15,
        help='Minimum time between two alert emails for this source, '
             '0 disables throttling.')
    alert_last_sent = fields.Datetime(
        readonly=True, copy=False, )
    rate_limit_per_minute = fields.Integer(
        help='Maximum requests per minute per client ip, 0 disables the '
             'limit. Enforced only while logging is enabled. Behind a '
             'reverse proxy, Odoo must run with proxy_mode enabled and the '
             'proxy must send X-Forwarded-Host (without it Odoo ignores '
             'proxy_mode) and X-Forwarded-For, otherwise all clients share '
             'the proxy address and the limit.')
