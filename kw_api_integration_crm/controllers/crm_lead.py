import logging

from odoo import http
from odoo.addons.kw_api.controllers.controller_base import kw_api_wrapper, \
    kw_api_route, KwApiError
from odoo.http import request

_logger = logging.getLogger(__name__)


class LeadController(http.Controller):

    @kw_api_route(
        methods=['GET'], route=['/kw_api/integration/lead'])
    @kw_api_wrapper(token=False, api_key=True, get_json=False, paginate=True)
    def kw_api_lead_get_list(self, kw_api, **kw):
        return kw_api.data_response(
            request.env['crm.lead'].sudo().search([]))

    @kw_api_route(
        methods=['GET'], route=['/kw_api/integration/lead/<int:obj_id>'])
    @kw_api_wrapper(token=False, api_key=True, get_json=False, )
    def kw_api_lead_get(self, kw_api, obj_id=None, **kw):
        obj_id = request.env['crm.lead'].sudo().search([
            ('id', '=', obj_id), ], limit=1).kw_get_api_data()
        if not obj_id:
            raise KwApiError('Data error', 'Wrong lead id')
        return kw_api.data_response(obj_id[0] if obj_id else {})

    @kw_api_route(
        methods=['POST'], route=['/kw_api/integration/lead'])
    @kw_api_wrapper(token=False, api_key=True, get_json=True,)
    def kw_api_leads_create(self, kw_api, **kw):
        data = kw_api.get_data_fields_by_name(
            request.env['crm.lead'].kw_api_fields())
        lead_id = request.env['crm.lead'].sudo().create(data)
        return kw_api.data_response(lead_id.kw_get_api_value())

    @kw_api_route(
        methods=['POST'], route=['/kw_api/integration/lead/<int:obj_id>'])
    @kw_api_wrapper(token=False, api_key=True, get_json=True,)
    def kw_api_leads_update(self, kw_api, obj_id=None, **kw):
        lead_id = request.env['crm.lead'].sudo().search([
            ('id', '=', obj_id), ], limit=1)
        if not lead_id:
            raise KwApiError('Data error', 'Wrong lead id')
        data = kw_api.get_data_fields_by_name(
            request.env['crm.lead'].kw_api_fields())
        lead_id.sudo().write(data)
        return kw_api.data_response(lead_id.kw_get_api_value())
