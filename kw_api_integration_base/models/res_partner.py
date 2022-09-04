import logging

from odoo import models

_logger = logging.getLogger(__name__)


class Partner(models.Model):
    _name = 'res.partner'
    _inherit = ['kw.api.model.mixin', 'res.partner']

    def kw_get_api_value(self):
        self.ensure_one()
        return {
            'id': self.id,
            'name': self.name,
            'ref': self.ref,
            'lang': self.lang,
            'website': self.website,
            'phone': self.phone,
            'email': self.email,
            'city': self.city,
            'street': self.street,
            'street2': self.street2,
        }
