import logging

from odoo import http
from odoo.addons.kw_api.controllers.controller_base import kw_api_wrapper, \
    kw_api_route
from odoo.http import request

_logger = logging.getLogger(__name__)


class CustomEndpointController(http.Controller):

    @kw_api_route(
        methods=['GET', 'POST', 'PUT', ],
        route=['/kw_api/custom/<string:api_name>'])
    @kw_api_wrapper(token=False, api_key=True, get_json=False, paginate=True)
    def kw_api_custom_response(self, kw_api, **kw):
        endpoint = request.env['kw.api.custom.endpoint'].sudo().search([
            ('api_name', '=', api_name)], limit=1)
        if not endpoint:
            raise KwApiError('Data error', 'Wrong ID')
        return kw_api.data_response(endpoint.response())
