import logging

from odoo import models, api

_logger = logging.getLogger(__name__)


class ApiAlien(models.AbstractModel):
    _name = 'kw.api.alien'
    _inherit = ['kw.datetime.extract.mixin', ]
    _description = 'API alien'

    @api.model
    def api_get_inbound_field_pairs(self, rec, **kw):
        if hasattr(rec, 'kw_api_get_inbound_field_pairs'):
            return rec.kw_api_get_inbound_field_pairs(**kw)
        return {f: f for f in rec._fields}

    @api.model
    def api_get_outbound_field_pairs(self, rec, **kw):
        if hasattr(rec, 'kw_api_get_outbound_field_pairs'):
            return rec.kw_api_get_outbound_field_pairs(**kw)
        return [{'field_name': f, 'api_name': f} for f in rec._fields]

    @api.model
    def api_get_data(self, rec, **kw):
        if hasattr(rec, 'kw_api_get_data'):
            return rec.kw_api_get_data(**kw)
        return [self.api_get_record_value(obj, **kw) for obj in rec]

    @api.model
    def api_get_record_value(self, rec, **kw):
        if hasattr(rec, 'kw_api_get_record_value'):
            return rec.kw_api_get_record_value(**kw)
        if not rec:
            return False
        rec.ensure_one()
        outbound_field_pairs = kw.get('outbound_field_pairs')
        if not outbound_field_pairs:
            outbound_field_pairs = self.api_get_outbound_field_pairs(rec, **kw)
        res = {'id': rec.id, 'write_date': rec.write_date, }
        for field in outbound_field_pairs:
            res.update(self.api_get_field_value(rec, **field))
        return res

    @api.model
    def api_get_field_value(self, rec, field_name, api_name='', **kw):
        if hasattr(rec, 'kw_api_get_field_value'):
            return rec.kw_api_get_field_value(
                field_name=field_name, api_name=api_name, **kw)
        if not rec:
            return {}
        rec.ensure_one()
        if not hasattr(rec, field_name):
            return {}
        api_name = api_name or field_name
        res = {api_name: getattr(rec, field_name)}
        field = rec._fields[field_name]
        if field.translate:
            res = self.api_get_translations(rec, field_name, api_name)
        elif field.type == 'many2one':
            res = {
                api_name: self.api_get_short_value(getattr(rec, field_name))}
        elif field.type in ['many2many', 'one2many', ]:
            field_value = getattr(rec, field_name)
            res = {api_name: []}
            for x in field_value:
                res[api_name].append(self.api_get_short_value(x))
        return res

    @api.model
    def api_get_short_value(self, rec, **kw):
        if hasattr(rec, 'kw_api_get_short_value'):
            return rec.kw_api_get_short_value(**kw)
        if not rec:
            return {}
        rec.ensure_one()
        res = {'id': rec.id, }
        if hasattr(rec, 'name'):
            res.update(self.api_get_translations(rec, 'name'))
        # name = record.name if hasattr(record, 'name')
        # else record.name_get()[0][1]
        return res

    @api.model
    def api_get_translations(self, rec, field_name, api_name='', **kw):
        if hasattr(rec, 'kw_api_get_translations'):
            return rec.kw_api_get_translations(
                field_name=field_name, api_name=api_name, **kw)
        rec.ensure_one()
        api_name = api_name or field_name
        field = rec._fields[field_name]
        res = {api_name: getattr(rec, field_name), }
        if not field.translate:
            return res
        for lang in self.env['res.lang'].sudo().search([]):
            res[f'{api_name}_{lang.iso_code}'] = getattr(
                rec.with_context(lang=lang.code), field_name)
        return res

    @api.model
    def api_search(self, model_name, **kw):
        m = self.env[model_name].sudo()
        if hasattr(m, 'kw_api_search'):
            return rec.kw_api_search(**kw)
        domain = []
        if kw.get('update_date'):
            update_date = kw.get('update_date')
            update_date = self.kw_mining_datetime(update_date, silent='True')
            domain.append(('write_date', '>', update_date))
        return self.env[model_name].sudo().search(domain)


class ApiMixin(models.AbstractModel):
    _name = 'kw.api.model.mixin'
    _inherit = ['kw.datetime.extract.mixin', ]
    _description = 'API model mixin'

    # @api.model
    # def kw_api_get_inbound_field_pairs(self):
    #     return self.env['kw.api.alien'].sudo().get_inbound_field_pairs(
    #         record=self)
    #
    # @api.model
    # def kw_api_outbound_field_pairs(self):
    #     return self.env['kw.api.alien'].sudo().get_outbound_field_pairs(
    #         record=self)
    #
    # def kw_api_get_short_value(self):
    #     return self.env['kw.api.alien'].sudo().get_short_value(record=self)
    #
    # def kw_api_get_record_value(self):
    #     if not self:
    #         return False
    #     self.ensure_one()
    #     res = {}
    #     for field in self.kw_api_outbound_field_pairs():
    #         res.update(self.kw_api_get_value(**field))
    #     return res
    #
    # def kw_api_get_data(self):
    #     return [obj.kw_api_get_record_value() for obj in self]
    #
    # def kw_api_get_value(self, field_name, api_name='', **kw):
    #     if not self:
    #         return {}
    #     self.ensure_one()
    #     if not hasattr(self, field_name):
    #         return {}
    #     api_name = api_name or field_name
    #     res = {api_name: getattr(self, field_name)}
    #     field = self._fields[field_name]
    #     if field.translate:
    #         res = self.kw_api_get_translations(field_name)
    #     elif field.type == 'many2one':
    #         res = {api_name: self.kw_api_get_alien_short_value(
    #             getattr(self, field_name))}
    #     elif field.type in ['many2many', 'one2many', ]:
    #         field_value = getattr(self, field_name)
    #         res = {api_name: []}
    #         for x in field_value:
    #             res[api_name].append(self.kw_api_get_alien_short_value(x))
    #     return res
    #
    # def kw_api_get_translations(self, field_name, api_name='', **kw):
    #     if not self:
    #         return False
    #     self.ensure_one()
    #     api_name = api_name or field_name
    #     field = self._fields[field_name]
    #     res = {api_name: getattr(self, field_name), }
    #     if not field.translate:
    #         return res
    #     for lang in self.env['res.lang'].sudo().search([]):
    #         res[f'{api_name}_{lang.iso_code}'] = getattr(
    #             self.with_context(lang=lang.code), field_name)
    #     return res
    #
    # @api.model
    # def kw_api_search(self, **kw):
    #     domain = []
    #     if kw.get('update_date'):
    #         update_date = kw.get('update_date')
    #         update_date = self.kw_mining_datetime(update_date, silent='True')
    #         domain.append(('write_date', '>', update_date))
    #     return self.search(domain)
