import logging
import secrets

from odoo import models, fields, api, _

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
        default=True, )
    allowed_ip_ids = fields.Many2many(
        comodel_name='kw.api.key.allowed.ips', )
    api_key = fields.Char(
        readonly=True, )
    description = fields.Text()

    _sql_constraints = [
        ('api_key_uniq', 'UNIQUE(api_key)', _('API-key must be unique'))]

    @api.model
    def create(self, vals):
        vals['api_key'] = secrets.token_urlsafe(120)
        return super(ApiKey, self).create(vals)

    def update_api_key(self):
        self.ensure_one()
        self.api_key = secrets.token_urlsafe(120)
