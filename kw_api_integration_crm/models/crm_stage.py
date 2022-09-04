import logging

from odoo import models

_logger = logging.getLogger(__name__)


class Stage(models.Model):
    _name = 'crm.stage'
    _inherit = ['kw.api.model.mixin', 'crm.stage']

    def kw_get_api_value(self):
        self.ensure_one()
        return {
            'id': self.id,
            'name': self.name,
        }
