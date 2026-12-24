import hashlib
import logging
import os
from datetime import timedelta

from odoo import fields, models, api, _

from ..core.exceptions import KwApiError
from ..tools import credential_hash, str2bool

_logger = logging.getLogger(__name__)

DEFAULT_TOKEN_EXPIRE_HOURS = 24
DEFAULT_REFRESH_TOKEN_EXPIRE_HOURS = 720
DEFAULT_TOKEN_BYTES = 40
# kw: the token is a sha256 of random bytes, so it is only as strong as
# the number of random bytes; 32 bytes (256 bits) is what sha256 can hold
MIN_TOKEN_BYTES = 32


class Token(models.Model):
    _name = 'kw.api.token'
    _inherit = ['kw.api.model.mixin', ]
    _description = 'API Token'

    name = fields.Char(
        string='Token (hash)', required=True, )
    user_id = fields.Many2one(
        comodel_name='res.users', required=True, )
    expire_date = fields.Datetime(
        required=True, )
    is_expired = fields.Boolean(
        compute='_compute_is_expired', )
    refresh_token = fields.Char(
        string='Refresh token (hash)', required=True, )
    refresh_token_expire_date = fields.Datetime(
        required=True, )
    is_refresh_token_expired = fields.Boolean(
        compute='_compute_is_expired', )

    _sql_constraints = [
        ('name_uniq', 'UNIQUE(name)', 'Token must be unique'),
        ('refresh_token_uniq', 'UNIQUE(refresh_token)',
         'Refresh token must be unique'), ]

    def _compute_is_expired(self):
        for obj in self:
            obj.is_expired = obj.expire_date < fields.Datetime.now() \
                if obj.expire_date else True
            if not obj.refresh_token_expire_date:
                obj.is_refresh_token_expired = True
            else:
                obj.is_refresh_token_expired = \
                    obj.refresh_token_expire_date < fields.Datetime.now()

    @api.model
    def _get_token_bytes(self):
        value = self.env['ir.config_parameter'].sudo().get_param(
            'kw_api.kw_api_token_length')
        try:
            token_bytes = int(value or DEFAULT_TOKEN_BYTES)
        except (TypeError, ValueError):
            token_bytes = DEFAULT_TOKEN_BYTES
        if token_bytes < MIN_TOKEN_BYTES:
            _logger.warning(
                'kw_api.kw_api_token_length is %s, below the minimum of %s '
                'random bytes: %s bytes are used', value, MIN_TOKEN_BYTES,
                MIN_TOKEN_BYTES)
            token_bytes = MIN_TOKEN_BYTES
        return token_bytes

    @api.model
    def generate_token_string(self):
        token_length = self._get_token_bytes()
        prefix = self.env['ir.config_parameter'].sudo(
        ).get_param('kw_api.kw_api_token_prefix') or ''
        r_bytes = os.urandom(token_length)
        return '{}{}'.format(prefix, str(hashlib.sha256(r_bytes).hexdigest()))

    @api.model
    def get_by_refresh_token(self, refresh_token):
        obj = self.search([
            ('refresh_token', '=', credential_hash(refresh_token))], limit=1)
        if not obj or not obj.user_id.active or obj.user_id.share:
            raise KwApiError('auth_error', _('Wrong token'))
        if obj.is_refresh_token_expired:
            raise KwApiError(
                'auth_error', _('No token were given or given wrong one'),
                'refresh_token_expired')
        return obj

    @api.model
    def refresh_token_by_refresh_token(self, refresh_token):
        obj = self.get_by_refresh_token(refresh_token)
        obj.update_token(both=True)
        return obj

    def update_token(self, both=False):
        self.ensure_one()
        expire_hours = int(self.env['ir.config_parameter'].sudo(
        ).get_param(
            'kw_api.kw_api_token_expire_hours', DEFAULT_TOKEN_EXPIRE_HOURS))
        refresh_expire_hours = int(self.env['ir.config_parameter'].sudo(
        ).get_param(
            'kw_api.kw_api_refresh_token_expire_hours',
            DEFAULT_REFRESH_TOKEN_EXPIRE_HOURS))
        plain = {}
        for obj in self:
            plain = {'name': self.generate_token_string()}
            data = {
                'name': credential_hash(plain['name']),
                'expire_date':
                    fields.Datetime.now() + timedelta(hours=expire_hours), }
            if not obj.refresh_token or both:
                plain['refresh_token'] = self.generate_token_string()
                data['refresh_token'] = \
                    credential_hash(plain['refresh_token'])
                data['refresh_token_expire_date'] = \
                    fields.Datetime.now() + timedelta(
                        hours=refresh_expire_hours)
            obj.write(data)
        return plain

    @api.model
    def default_get(self, vals):
        expire_hours = int(self.env['ir.config_parameter'].sudo(
        ).get_param(
            'kw_api.kw_api_token_expire_hours', DEFAULT_TOKEN_EXPIRE_HOURS))
        refresh_expire_hours = int(self.env['ir.config_parameter'].sudo(
        ).get_param(
            'kw_api.kw_api_refresh_token_expire_hours',
            DEFAULT_REFRESH_TOKEN_EXPIRE_HOURS))
        res = super().default_get(vals)
        res['name'] = self.generate_token_string()
        res['expire_date'] = \
            fields.Datetime.now() + timedelta(hours=expire_hours)
        res['refresh_token_expire_date'] = \
            fields.Datetime.now() + timedelta(hours=refresh_expire_hours)
        res['refresh_token'] = self.generate_token_string()
        return res

    def kw_api_get_record_value(self, plain=None):
        self.ensure_one()
        plain = plain or {}
        return {
            'name': plain.get('name', self.name),
            'user_id': self.user_id.id,
            'expire_date': self.expire_date,
            'is_expired': self.is_expired,
            'refresh_token': plain.get('refresh_token', self.refresh_token),
            'refresh_token_expire_date': self.refresh_token_expire_date,
            'is_refresh_token_expired': self.is_refresh_token_expired, }

    @api.model_create_multi
    def create(self, vals_list):
        one_token_per_user = str2bool(self.env['ir.config_parameter'].sudo(
        ).get_param('kw_api.kw_api_one_token_per_user'))
        for vals in vals_list:
            for field_name in ('name', 'refresh_token'):
                vals[field_name] = credential_hash(
                    vals.get(field_name) or self.generate_token_string())
            if one_token_per_user and vals.get('user_id'):
                self.search([('user_id', '=', vals['user_id'])]).unlink()
        return super().create(vals_list)
