import logging

from odoo import http
from odoo.addons.kw_api.controllers.controller_base import kw_api_wrapper, \
    kw_api_route
from odoo.http import request

_logger = logging.getLogger(__name__)


class ProductTemplateController(http.Controller):

    @kw_api_route(
        methods=['GET'], route=['/kw_api/integration/product_template'])
    @kw_api_wrapper(token=False, api_key=True, get_json=False, paginate=True)
    def kw_api_product_get_list(self, kw_api, **kw):
        return kw_api.list_response(
            request.env['product.template'].sudo().kw_api_search(**kw))

    @kw_api_route(
        methods=['GET'],
        route=['/kw_api/integration/product_template/<int:obj_id>'])
    @kw_api_wrapper(token=False, api_key=True, get_json=False, )
    def kw_api_product_get(self, kw_api, obj_id=None, **kw):
        return kw_api.get_response(
            request.env['product.template'].sudo(), obj_id=obj_id, )

    @kw_api_route(
        methods=['POST'], route=['/kw_api/integration/product_template'])
    @kw_api_wrapper(token=False, api_key=True, get_json=True, )
    def kw_api_products_create(self, kw_api, **kw):
        return kw_api.create_response(
            request.env['product.template'].sudo(), **kw)

    @kw_api_route(
        methods=['POST'],
        route=['/kw_api/integration/product_template/<int:obj_id>'])
    @kw_api_wrapper(token=False, api_key=True, get_json=True, )
    def kw_api_products_update(self, kw_api, obj_id=None, **kw):
        return kw_api.update_response(
            request.env['product.template'].sudo(), obj_id=obj_id, **kw)
