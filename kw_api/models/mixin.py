import logging

from odoo import models, api

_logger = logging.getLogger(__name__)


class ApiMixin(models.AbstractModel):
    _name = 'kw.api.model.mixin'
    _inherit = ['kw.datetime.extract.mixin', ]
    _description = 'API model mixin'

    @api.model
    def kw_api_inbound_field_pairs(self):
        return {f: f for f in self._fields}

    @api.model
    def kw_api_outbound_field_pairs(self):
        return [{'field_name': f, 'api_name': f} for f in self._fields]

    def kw_api_get_short_value(self):
        if not self:
            return False
        self.ensure_one()
        name = self.name if hasattr(self, 'name') else self.name_get()[0][1]
        return {'id': self.id, 'name': name}

    def kw_api_get_record_value(self):
        if not self:
            return False
        self.ensure_one()
        res = {}
        for field in self.kw_api_outbound_field_pairs():
            res.update(self.kw_api_get_value(**field))
        return res

    def kw_api_get_data(self):
        return [obj.kw_api_get_record_value() for obj in self]

    def kw_api_get_value(self, field_name, api_name='', **kw):
        if not self:
            return {}
        self.ensure_one()
        if not hasattr(self, field_name):
            return {}
        api_name = api_name or field_name
        res = {api_name: getattr(self, field_name)}
        field = self._fields[field_name]
        if field.translate:
            res = self.kw_api_get_translations(field_name)
        elif field.type == 'many2one':
            field_value = getattr(self, field_name)
            if hasattr(field_value, 'kw_api_get_short_value'):
                res = {api_name:
                       getattr(self, field_name).kw_api_get_short_value()}
            else:
                res = {api_name: {
                    'id': field_value.id, 'name': field_value.name}}
        return res

    def kw_api_get_translations(self, field_name, api_name='', **kw):
        if not self:
            return False
        self.ensure_one()
        api_name = api_name or field_name
        field = self._fields[field_name]
        res = {api_name: getattr(self, field_name), }
        if not field.translate:
            return res
        for lang in self.env['res.lang'].sudo().search([]):
            res[f'{api_name}_{lang.iso_code}'] = getattr(
                self.with_context(lang=lang.code), field_name)
        return res

    @api.model
    def kw_api_search(self, **kw):
        domain = []
        if kw.get('update_date'):
            update_date = kw.get('update_date')
            update_date = self.kw_mining_datetime(update_date, silent='True')
            domain.append(('write_date', '>', update_date))
        return self.search(domain)
