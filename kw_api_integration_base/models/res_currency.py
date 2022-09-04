import logging

from odoo import models

_logger = logging.getLogger(__name__)


class Currency(models.Model):
    _name = 'res.currency'
    _inherit = ['kw.api.model.mixin', 'res.currency']

    def kw_get_api_value(self):
        self.ensure_one()
        return {
            'id': self.id,
            'name': self.name,
            'symbol': self.symbol,
            'rate': self.rate,
            'rounding': self.rounding,
            'decimal_places': self.decimal_places,
            'position': self.position,
            'date': self.date,
            'currency_unit_label': self.currency_unit_label,
            'currency_subunit_label': self.currency_subunit_label,
        }
