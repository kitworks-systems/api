import logging

from odoo import models

_logger = logging.getLogger(__name__)


class Lang(models.Model):
    _name = 'res.lang'
    _inherit = ['kw.api.model.mixin', 'res.lang']

    def kw_get_api_value(self):
        self.ensure_one()
        return {
            'id': self.id,
            'name': self.name,
            'code': self.code,
            'iso_code': self.iso_code,
            'url_code': self.url_code,
            'direction': self.direction,
            'date_format': self.date_format,
            'time_format': self.time_format,
            'week_start': self.week_start,
            'grouping': self.grouping,
            'decimal_point': self.decimal_point,
            'thousands_sep': self.thousands_sep,
        }
