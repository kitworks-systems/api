import logging

from odoo import models

_logger = logging.getLogger(__name__)


class Users(models.Model):
    _name = 'res.users'
    _inherit = ['kw.api.model.mixin', 'res.users']

    def kw_get_api_value(self):
        self.ensure_one()
        return {
            'id': self.id,
            'name': self.name,
            'login': self.login,
            'email': self.email,
            'partner_id': self.partner_id.kw_get_api_short_value(),
        }
