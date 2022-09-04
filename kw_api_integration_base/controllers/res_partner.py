import logging

from odoo import http
from odoo.addons.kw_api.controllers.controller_base import kw_api_wrapper, \
    kw_api_route, KwApiError
from odoo.http import request

_logger = logging.getLogger(__name__)


class PartnerController(http.Controller):

    @kw_api_route(
        methods=['GET'], route=['/kw_api/integration/partner'])
    @kw_api_wrapper(token=False, api_key=True, get_json=False, paginate=True)
    def kw_api_partner_get_list(self, kw_api, **kw):
        return kw_api.data_response(
            request.env['res.partner'].sudo().search([]))

    @kw_api_route(
        methods=['GET'], route=['/kw_api/integration/partner/<int:obj_id>'])
    @kw_api_wrapper(token=False, api_key=True, get_json=False, )
    def kw_api_partner_get(self, kw_api, obj_id=None, **kw):
        obj_id = request.env['res.partner'].sudo().search([
            ('id', '=', obj_id), ], limit=1).kw_get_api_data()
        if not obj_id:
            raise KwApiError('Data error', 'Wrong partner id')
        return kw_api.data_response(obj_id[0] if obj_id else {})

    @kw_api_route(
        methods=['POST'], route=['/kw_api/integration/partner'])
    @kw_api_wrapper(token=False, api_key=True, get_json=True,)
    def kw_api_partners_create(self, kw_api, **kw):
        data = kw_api.get_data_fields_by_name(
            request.env['res.partner'].kw_api_fields())
        partner_id = request.env['res.partner'].sudo().create(data)
        return kw_api.data_response(partner_id.kw_get_api_value())

    @kw_api_route(
        methods=['POST'], route=['/kw_api/integration/partner/<int:obj_id>'])
    @kw_api_wrapper(token=False, api_key=True, get_json=True,)
    def kw_api_partners_update(self, kw_api, obj_id=None, **kw):
        partner_id = request.env['res.partner'].sudo().search([
            ('id', '=', obj_id), ], limit=1)
        if not partner_id:
            raise KwApiError('Data error', 'Wrong partner id')
        data = kw_api.get_data_fields_by_name(
            request.env['res.partner'].kw_api_fields())
        partner_id.sudo().write(data)
        return kw_api.data_response(partner_id.kw_get_api_value())
