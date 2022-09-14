import logging

from odoo import models

_logger = logging.getLogger(__name__)


class Partner(models.Model):
    _name = 'res.partner'
    _inherit = ['kw.api.model.mixin', 'res.partner']

    def kw_api_outbound_field_pairs(self):
        f_list = ['id', 'name', 'ref', 'lang',
                  'website', 'phone', 'mobile', 'email',
                  'country_id', 'state_id', 'city', 'street', 'street2', ]
        return [{'field_name': x} for x in f_list]
