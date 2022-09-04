import logging

from odoo import models, api

_logger = logging.getLogger(__name__)


class ApiMixin(models.AbstractModel):
    _name = 'kw.api.model.mixin'
    _description = 'API model mixin'

    def kw_get_api_value(self):
        if not self:
            return False
        self.ensure_one()
        return {}

    def kw_get_api_short_value(self):
        if not self:
            return False
        self.ensure_one()
        return {'id': self.id, 'name': self.name_get()[0][1]}

    def kw_get_api_data(self):
        return [obj.kw_get_api_value() for obj in self]

    def kw_api_get_translations(self, field_name):
        if not self:
            return False
        self.ensure_one()
        field = self._fields[field_name]
        if not field.translate:
            return field
        res = {field.name: getattr(self, field.name), }
        for lang in self.env['res.lang'].sudo().search([]):
            res[f'{field.name}_{lang.iso_code}'] = getattr(
                self.with_context(lang=lang.code), field.name)
        return res

    @api.model
    def kw_api_fields(self):
        return [(f, f) for f in self._fields]
