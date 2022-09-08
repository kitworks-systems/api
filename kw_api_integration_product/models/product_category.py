import logging

from odoo import models

_logger = logging.getLogger(__name__)


class ProductCategory(models.Model):
    _name = 'product.category'
    _inherit = ['kw.api.model.mixin', 'product.category']

    def kw_api_outbound_field_pairs(self):
        f_list = [
            'id', 'name', 'parent_id']
        return [{'field_name': x} for x in f_list]
