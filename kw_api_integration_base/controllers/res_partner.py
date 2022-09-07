import logging

from odoo import http
from odoo.addons.kw_api.controllers.controller_base import kw_api_wrapper, \
    kw_api_route
from odoo.http import request

_logger = logging.getLogger(__name__)


class PartnerController(http.Controller):

    @kw_api_route(methods=['GET'], route=['/kw_api/integration/partner'])
    @kw_api_wrapper(token=False, api_key=True, get_json=False, paginate=True)
    def kw_api_partner_list(self, kw_api, **kw):
        return kw_api.list_response(
            request.env['res.partner'].sudo(), **kw)

    @kw_api_route(
        methods=['GET'], route=['/kw_api/integration/partner/<int:obj_id>'])
    @kw_api_wrapper(token=False, api_key=True, get_json=False, )
    def kw_api_partner_get(self, kw_api, obj_id=None, **kw):
        return kw_api.get_response(
            request.env['res.partner'].sudo(), obj_id=obj_id, )

    @kw_api_route(
        methods=['POST'], route=['/kw_api/integration/partner'])
    @kw_api_wrapper(token=False, api_key=True, get_json=True, )
    def kw_api_partner_create(self, kw_api, **kw):
        return kw_api.create_response(request.env['res.partner'].sudo(), **kw)

    @kw_api_route(
        methods=['POST'], route=['/kw_api/integration/partner/<int:obj_id>'])
    @kw_api_wrapper(token=False, api_key=True, get_json=True, )
    def kw_api_partner_update(self, kw_api, obj_id=None, **kw):
        return kw_api.update_response(
            request.env['res.partner'].sudo(), obj_id=obj_id, **kw)
