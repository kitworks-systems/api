import logging

from odoo import models

_logger = logging.getLogger(__name__)


class Lang(models.Model):
    _name = 'res.lang'
    _inherit = ['kw.api.model.mixin', 'res.lang']

    def kw_api_outbound_field_pairs(self):
        f_list = ['id', 'name', 'code', 'iso_code', 'url_code', 'direction',
                  'date_format', 'time_format', 'week_start', 'grouping',
                  'decimal_point', 'thousands_sep', ]
        return [{'field_name': x} for x in f_list]
