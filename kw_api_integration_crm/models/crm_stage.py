import logging

from odoo import models

_logger = logging.getLogger(__name__)


class Stage(models.Model):
    _name = 'crm.stage'
    _inherit = ['kw.api.model.mixin', 'crm.stage']

    def kw_api_outbound_field_pairs(self):
        return [{'field_name': x} for x in ['id', 'name', ]]
