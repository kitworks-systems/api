import logging

from odoo import models

_logger = logging.getLogger(__name__)


class Currency(models.Model):
    _name = 'res.currency'
    _inherit = ['kw.api.model.mixin', 'res.currency']

    def kw_api_outbound_field_pairs(self):
        f_list = ['id', 'name', 'symbol', 'rate', 'rounding', 'decimal_places',
                  'position', 'date', 'currency_unit_label',
                  'currency_subunit_label', ]
        return [{'field_name': x} for x in f_list]
