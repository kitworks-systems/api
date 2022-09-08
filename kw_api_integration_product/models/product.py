import logging

from odoo import models

_logger = logging.getLogger(__name__)


class Product(models.Model):
    _name = 'product.product'
    _inherit = ['kw.api.model.mixin', 'product.product']

    def kw_api_outbound_field_pairs(self):
        f_list = [
            'id', 'name', 'sale_ok', 'description', 'description_purchase',
            'description_sale', 'type', 'categ_id', 'list_price',
            'standard_price', 'price_extra', 'taxes_id', 'purchase_ok',
            'active', 'color', 'is_product_variant', 'default_code',
            'barcode', 'images_url', 'currency_id',
        ]
        return [{'field_name': x} for x in f_list]

    def kw_api_get_record_value(self):
        res = super().kw_api_get_record_value()
        res['product_template_attribute_value_ids'] = []
        if not self.product_template_attribute_value_ids:
            return res
        for x in self.product_template_attribute_value_ids:
            res['product_template_attribute_value_ids'].append(
                x.kw_api_get_record_value())
        return res
