import logging

from odoo import fields, models

_logger = logging.getLogger(__name__)


class Users(models.Model):
    _inherit = 'res.users'

    kw_api_token_ids = fields.One2many(
        comodel_name='kw.api.token', string='API token',
        inverse_name='user_id', )

    def write(self, vals):
        res = super().write(vals)
        if 'password' in vals or ('active' in vals and not vals['active']):
            tokens = self.sudo().kw_api_token_ids
            if tokens:
                _logger.info(
                    'Revoking %s API token(s) of users %s: %s',
                    len(tokens), self.ids,
                    'password changed' if 'password' in vals
                    else 'user archived')
                tokens.unlink()
        return res
