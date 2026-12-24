import logging
import secrets

from odoo import models, fields, _

from ..tools import credential_hash

_logger = logging.getLogger(__name__)


class ApiKeyAllowedIps(models.Model):
    _name = 'kw.api.key.allowed.ips'
    _description = 'ApiKeyAllowedIps'

    name = fields.Char(
        required=True, )
    ip = fields.Char(
        required=True, )


class ApiKey(models.Model):
    _name = 'kw.api.key'
    _description = 'API-key'

    name = fields.Char(
        required=True, )
    active = fields.Boolean(
        default=True, )
    code = fields.Char(
        required=True, )
    is_ip_required = fields.Boolean(
        default=True,
        help='Accept the key only from the allowed IP addresses. The '
             'client address is the one Odoo sees: behind a reverse proxy, '
             'Odoo must run with proxy_mode enabled and the proxy must '
             'send X-Forwarded-Host (without it Odoo ignores proxy_mode) '
             'and X-Forwarded-For. Otherwise every request comes from the '
             'proxy address: if that address is allowed, any client is '
             'accepted, and all clients share one per-ip rate limit.', )
    rate_limit_per_minute = fields.Integer(
        help='Maximum requests per minute for this key, 0 disables the '
             'limit. Enforced only on endpoints with enabled logging.')
    allowed_ip_ids = fields.Many2many(
        comodel_name='kw.api.key.allowed.ips',
        help='Client IP addresses the key is accepted from when "Is IP '
             'required" is set (see its help about reverse proxies).', )
    api_key = fields.Char(
        string='API key (preview)',
        readonly=True, )
    api_key_hash = fields.Char(
        readonly=True, copy=False, index=True, )
    description = fields.Text()

    _sql_constraints = [
        ('api_key_hash_uniq', 'UNIQUE(api_key_hash)',
         'API-key must be unique')]

    @staticmethod
    def _key_preview(plain):
        return '{}...{}'.format(plain[:4], plain[-4:])

    def _generate_api_key(self):
        self.ensure_one()
        plain = secrets.token_urlsafe(120)
        self.write({
            'api_key_hash': credential_hash(plain),
            'api_key': self._key_preview(plain), })
        return plain

    def action_generate_api_key(self):
        self.ensure_one()
        plain = self._generate_api_key()
        return {
            'type': 'ir.actions.act_window',
            'name': _('API key'),
            'res_model': 'kw.api.key.reveal',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_key_plain': plain},
        }
