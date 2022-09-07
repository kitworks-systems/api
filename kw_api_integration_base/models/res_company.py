import logging

from odoo import models

_logger = logging.getLogger(__name__)


class Company(models.Model):
    _name = 'res.company'
    _inherit = ['kw.api.model.mixin', 'res.company']

    def kw_api_outbound_field_pairs(self):
        return [{'field_name': x} for x in ['id', 'name', ]]
