import logging

from odoo import models

_logger = logging.getLogger(__name__)


class Team(models.Model):
    _name = 'crm.team'
    _inherit = ['kw.api.model.mixin', 'crm.team']

    def kw_api_outbound_field_pairs(self):
        return [{'field_name': x} for x in ['id', 'name', ]]
