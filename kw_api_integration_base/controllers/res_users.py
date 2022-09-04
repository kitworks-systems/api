import logging

from odoo import http
from odoo.addons.kw_api.controllers.controller_base import kw_api_wrapper, \
    kw_api_route, KwApiError
from odoo.http import request

_logger = logging.getLogger(__name__)


class UsersController(http.Controller):

    @kw_api_route(
        methods=['GET'], route=['/kw_api/integration/users'])
    @kw_api_wrapper(token=False, api_key=True, get_json=False, paginate=True)
    def kw_api_users_get_list(self, kw_api, **kw):
        return kw_api.data_response(
            request.env['res.users'].sudo().search([]))

    @kw_api_route(
        methods=['GET'], route=['/kw_api/integration/users/<int:obj_id>'])
    @kw_api_wrapper(token=False, api_key=True, get_json=False, )
    def kw_api_users_get(self, kw_api, obj_id=None, **kw):
        obj_id = request.env['res.users'].sudo().search([
            ('id', '=', obj_id), ], limit=1).kw_get_api_data()
        if not obj_id:
            raise KwApiError('Data error', 'Wrong users id')
        return kw_api.data_response(obj_id[0] if obj_id else {})
