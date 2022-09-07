import logging

from odoo import http
from odoo.addons.kw_api.controllers.controller_base import kw_api_wrapper, \
    kw_api_route
from odoo.http import request

_logger = logging.getLogger(__name__)


class LangController(http.Controller):

    @kw_api_route(methods=['GET'], route=['/kw_api/integration/lang'])
    @kw_api_wrapper(token=False, api_key=True, get_json=False, paginate=True)
    def kw_api_lang_get_list(self, kw_api, **kw):
        return kw_api.list_response(
            request.env['res.lang'].sudo().kw_api_search(**kw))

    @kw_api_route(
        methods=['GET'], route=['/kw_api/integration/lang/<int:obj_id>'])
    @kw_api_wrapper(token=False, api_key=True, get_json=False, )
    def kw_api_lang_get(self, kw_api, obj_id=None, **kw):
        return kw_api.get_response(
            request.env['res.lang'].sudo(), obj_id=obj_id, )
