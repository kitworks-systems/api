import logging

from odoo import models

_logger = logging.getLogger(__name__)


class Country(models.Model):
    _name = 'res.country'
    _inherit = ['kw.api.model.mixin', 'res.country']

    def kw_api_outbound_field_pairs(self):
        f_list = ['id', 'name', 'code', 'currency_id', 'image_url',
                  'phone_code', 'name_position', 'state_required',
                  'zip_required', ]
        return [{'field_name': x} for x in f_list]
