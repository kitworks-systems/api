import logging

from odoo import models

_logger = logging.getLogger(__name__)


class Team(models.Model):
    _name = 'crm.team'
    _inherit = ['kw.api.model.mixin', 'crm.team']

    def kw_get_api_value(self):
        self.ensure_one()
        return {
            'id': self.id,
            'name': self.name,
        }
