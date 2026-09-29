import functools
import logging

import werkzeug.routing

from odoo import api, models

from ..controllers.custom_endpoint import CustomEndpointController

_logger = logging.getLogger(__name__)

CUSTOM_PATH_ROUTING = {
    'type': 'kw_api',
    'auth': 'none',
    'methods': ['GET', 'POST', 'DELETE', 'OPTIONS'],
    'website': False,
    'csrf': False,
    'save_session': False,
    'readonly': False,
    'kw_dynamic_auth': True,
    'kw_defer_log': True,
    'kw_get_json': False,
}


class IrHttp(models.AbstractModel):
    _inherit = 'ir.http'

    @api.model
    def _generate_routing_rules(self, modules, converters):
        yield from super()._generate_routing_rules(modules, converters)
        if 'kw_api_custom_endpoint' in modules:
            yield from self._kw_api_custom_path_rules()

    @api.model
    def _kw_api_custom_path_rules(self):
        try:
            with self.env.cr.savepoint():
                self.env.cr.execute(
                    "SELECT api_name, route_path"
                    " FROM kw_api_custom_endpoint"
                    " WHERE active AND route_path IS NOT NULL"
                    " AND route_path != ''")
                rows = self.env.cr.fetchall()
        except Exception as e:
            _logger.warning('Custom route paths are unavailable: %s', e)
            return
        converters = self._get_converters()
        for api_name, route_path in rows:
            routes = [route_path, route_path + '/<string:obj_id>']
            if not self._kw_api_validate_routes(routes, converters):
                _logger.warning(
                    'Custom endpoint %s: route_path %r is invalid and '
                    'was skipped from routing.', api_name, route_path)
                continue
            routing = dict(CUSTOM_PATH_ROUTING, routes=routes)
            endpoint = self._kw_api_make_endpoint(api_name, routing)
            for url in routes:
                yield url, endpoint

    @staticmethod
    def _kw_api_validate_routes(routes, converters):
        try:
            validation_map = werkzeug.routing.Map(converters=converters)
            for url in routes:
                validation_map.add(werkzeug.routing.Rule(url))
        except Exception:
            return False
        return True

    @staticmethod
    def _kw_api_make_endpoint(api_name, routing):
        method = CustomEndpointController().kw_api_custom_response

        def handler(*args, **params):
            params.pop('api_name', None)
            return method(*args, api_name=api_name, **params)

        functools.update_wrapper(handler, method)
        handler.routing = routing
        return handler
