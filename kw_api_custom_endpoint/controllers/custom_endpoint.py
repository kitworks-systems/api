import logging

from odoo import http
from odoo.addons.kw_api.controllers.controller_base import kw_api_route, KwApi
from odoo.http import request

_logger = logging.getLogger(__name__)


class CustomEndpointController(http.Controller):

    @kw_api_route(
        methods=['GET', 'POST', 'DELETE'],
        route=['/kw_api/custom/<string:api_name>',
               '/kw_api/custom/<string:api_name>/<int:obj_id>'])
    def kw_api_custom_response(self, api_name, obj_id=False, **kw):
        endpoint = request.env['kw.api.custom.endpoint'].sudo().search([
            ('api_name', '=', api_name)], limit=1)

        if not endpoint:
            return KwApi().response(
                code=404, error='404: Not Found', data={'error': {
                    'code': '404', 'message': '404: Not Found'}}, )

        kw_api = KwApi(**endpoint.kwapi_params())

        if request.httprequest.method == 'POST':
            return endpoint.change(kw_api=kw_api, obj_id=obj_id, **kw)

        return endpoint.response(kw_api=kw_api, obj_id=obj_id, **kw)