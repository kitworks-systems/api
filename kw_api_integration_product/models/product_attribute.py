import logging

from odoo import models

_logger = logging.getLogger(__name__)


class ProductTemplateAttributeValue(models.Model):
    _name = 'product.template.attribute.value'
    _inherit = ['kw.api.model.mixin', 'product.template.attribute.value']

    def kw_api_outbound_field_pairs(self):
        f_list = [
            'id', 'name', 'product_attribute_value_id', 'attribute_line_id',
            'price_extra', 'currency_id', 'attribute_id', 'html_color',
            'is_custom', 'display_type',
        ]
        return [{'field_name': x} for x in f_list]


class ProductTemplateAttributeLine(models.Model):
    _name = 'product.template.attribute.line'
    _inherit = ['kw.api.model.mixin', 'product.template.attribute.line']

    def kw_api_outbound_field_pairs(self):
        f_list = [
            'id', 'attribute_id', 'value_ids',
        ]
        return [{'field_name': x} for x in f_list]
