import logging

from odoo import models

_logger = logging.getLogger(__name__)


class Users(models.Model):
    _name = 'res.users'
    _inherit = ['kw.api.model.mixin', 'res.users']

    def kw_api_outbound_field_pairs(self):
        f_list = ['id', 'name', 'login', 'email', 'partner_id', ]
        return [{'field_name': x} for x in f_list]
