import logging

from odoo import http
from odoo.http import request, Response

from odoo.addons.kw_api.core.auth import KwApiAuth
from odoo.addons.kw_api.core.dispatcher import kw_api_route
from odoo.addons.kw_api.core.exceptions import KwApiError
from odoo.addons.kw_api.core.logger import KwApiLogger
from odoo.addons.kw_api.core.response import KwApiResponse

_logger = logging.getLogger(__name__)

FORBIDDEN_OPERATIONS = {
    'update': 'is_update_enabled',
    'create': 'is_create_enabled',
    'delete': 'is_delete_enabled',
    'get': 'is_get_enabled',
    'list': 'is_list_enabled',
}


class CustomEndpointController(http.Controller):

    @staticmethod
    def _check_operation(endpoint, operation):
        if not endpoint[FORBIDDEN_OPERATIONS[operation]]:
            raise KwApiError(
                'forbidden', '403: %s forbidden' % operation.capitalize(),
                http_status=403)

    @staticmethod
    def _prepare_context(ctx, endpoint):
        ctx.routing.update(endpoint.routing_params())
        ctx.response = KwApiResponse(request.env, fmt=endpoint.type)
        ctx.logger = KwApiLogger.from_source(
            request.env, endpoint.kw_http_request_log_source_id)
        ctx.begin_log()
        ctx.auth = KwApiAuth.resolve(request, ctx.routing)
        ctx.logger.update({'login': ctx.auth.login})
        # kw: rate limit first, so anonymous requests are limited
        ctx.enforce_rate_limit()
        if endpoint.is_api_key_required:
            ctx.require_api_key()
            key = ctx.auth.api_key
            if key and key.custom_endpoint_ids \
                    and endpoint not in key.custom_endpoint_ids:
                raise KwApiError(
                    'forbidden',
                    '403: API key is not allowed on this endpoint',
                    http_status=403)
        if endpoint.is_token_required:
            ctx.require_token()
        ctx.allow_log_body()
        KwApiAuth.apply_to_env(request, ctx.auth)
        ctx.parse_body()
        ctx.parse_pagination(request.httprequest.args)

    @kw_api_route(
        methods=['GET', 'POST', 'DELETE', 'OPTIONS'],
        route=['/kw_api/custom/<string:api_name>',
               '/kw_api/custom/<string:api_name>/<string:obj_id>'],
        kw_dynamic_auth=True, kw_defer_log=True, kw_get_json=False, )
    def kw_api_custom_response(self, ctx, api_name, obj_id=False, **kw):
        ctx.routing['kw_cors_headers'] = True
        endpoint = request.env['kw.api.custom.endpoint'].sudo()
        # psycopg2 refuses a NUL character: such a name is an unknown one
        if '\x00' not in api_name:
            endpoint = endpoint.search([
                ('api_name', '=', api_name)], limit=1)

        if not endpoint:
            ctx.begin_log()
            ctx.enforce_rate_limit()
            raise KwApiError(
                'not_found', '404: Not Found', http_status=404)

        ctx.routing['kw_cors_headers'] = endpoint.is_cors_required

        if request.httprequest.method == 'OPTIONS':
            if not endpoint.is_cors_required:
                raise KwApiError(
                    'method_not_allowed', '405: Method Not Allowed',
                    http_status=405)
            return Response(status=204)

        self._prepare_context(ctx, endpoint)

        if obj_id:
            model_id_field_rec = request.env['ir.model.fields'].sudo(
            ).search(
                [('model', '=', endpoint.model_id.model),
                 ('name', '=', endpoint.model_id_field)], limit=1)
            if model_id_field_rec.ttype == 'integer':
                try:
                    obj_id = int(obj_id)
                except (TypeError, ValueError):
                    raise KwApiError(
                        'not_found', '404: Not Found', http_status=404)
            elif model_id_field_rec.ttype != 'char':
                raise KwApiError(
                    'not_found', '404: Not Found', http_status=404)

        kw = dict(kw, request_method=request.httprequest.method)
        kw.pop('ctx', None)

        if request.httprequest.method == 'POST':
            self._check_operation(
                endpoint, 'update' if obj_id else 'create')
            response = endpoint.change(ctx=ctx, obj_id=obj_id, **kw)
        elif request.httprequest.method == 'DELETE':
            self._check_operation(endpoint, 'delete')
            response = endpoint.delete(ctx=ctx, obj_id=obj_id, **kw)
        else:
            self._check_operation(endpoint, 'get' if obj_id else 'list')
            if request.httprequest.args.get('update_date'):
                kw['update_date'] = \
                    request.httprequest.args.get('update_date')
            response = endpoint.response(ctx=ctx, obj_id=obj_id, **kw)

        return response
