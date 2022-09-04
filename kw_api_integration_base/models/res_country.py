import logging

from odoo import models

_logger = logging.getLogger(__name__)


class Country(models.Model):
    _name = 'res.country'
    _inherit = ['kw.api.model.mixin', 'res.country']

    def kw_get_api_value(self):
        self.ensure_one()
        res = {
            'id': self.id,
            'code': self.code,
            'currency_id': self.currency_id.kw_get_api_short_value(),
            'image_url': self.image_url,
            'phone_code': self.phone_code,
            'name_position': self.name_position,
            'state_required': self.state_required,
            'zip_required': self.zip_required,
        }
        res.update(self.kw_api_get_translations('name'))
        return res
