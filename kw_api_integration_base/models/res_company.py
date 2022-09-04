import logging

from odoo import models

_logger = logging.getLogger(__name__)


class Company(models.Model):
    _name = 'res.company'
    _inherit = ['kw.api.model.mixin', 'res.company']

    def kw_get_api_value(self):
        self.ensure_one()
        res = {
            'id': self.id,
            'name': self.code,
        }
        return res
