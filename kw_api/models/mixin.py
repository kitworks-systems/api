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

    @api.model
    def kw_api_get_alien_short_value(self, record):
        if not record:
            return {}
        record.ensure_one()
        res = {'id': record.id, }
        if hasattr(record, 'name'):
            res.update(self.kw_api_get_alien_translations(record, 'name'))
        # name = record.name if hasattr(record, 'name')
        # else record.name_get()[0][1]
        return res

    def kw_api_get_short_value(self):
        return self.kw_api_get_alien_short_value(record=self)

    @api.model
    def kw_api_get_alien_translations(
            self, record, field_name, api_name='', **kw):
        record.ensure_one()
        _logger.info('kw_api_get_alien_translations')
        _logger.info(record)
        api_name = api_name or field_name
        field = record._fields[field_name]
        res = {api_name: getattr(record, field_name), }
        if not field.translate:
            return res
        for lang in self.env['res.lang'].sudo().search([]):
            res[f'{api_name}_{lang.iso_code}'] = getattr(
                record.with_context(lang=lang.code), field_name)
        return res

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
            res = {api_name: self.kw_api_get_alien_short_value(
                getattr(self, field_name))}
        elif field.type in ['many2many', 'one2many', ]:
            field_value = getattr(self, field_name)
            res = {api_name: []}
            for x in field_value:
                res[api_name].append(self.kw_api_get_alien_short_value(x))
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
