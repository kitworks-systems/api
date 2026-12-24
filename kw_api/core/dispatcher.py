import logging

from psycopg2 import IntegrityError
from werkzeug.exceptions import HTTPException

from odoo import http
from odoo.exceptions import (
    AccessDenied, AccessError, MissingError, UserError, ValidationError, )
from odoo.http import Dispatcher, Response

from .auth import KwApiAuth
from .context import KwApiContext, MASK, reject_reserved_query_params
from .exceptions import KwApiError
from .response import KwApiResponse

_logger = logging.getLogger(__name__)

# kw: the database error text names constraints, columns and the values of
# other records, so the client gets this; the details go to the logs
INTEGRITY_ERROR_MESSAGE = 'Data integrity error'

KW_ROUTING_KEYS = (
    'kw_token', 'kw_api_key', 'kw_paginate', 'kw_get_json',
    'kw_log_source', 'kw_dynamic_auth', 'kw_defer_log', 'kw_log_body',
    'kw_defer_log_body',
)

ODOO_EXCEPTION_MAP = (
    ((AccessDenied, AccessError), 'access_error', 403),
    ((MissingError,), 'not_found', 404),
    ((UserError,), 'user_error', 400),
)

CORS_HEADERS = {
    'Access-Control-Allow-Origin': '*',
    'Access-Control-Allow-Methods': 'GET, POST, PUT, DELETE, OPTIONS',
    'Access-Control-Allow-Headers':
        'Origin, X-Requested-With, Content-Type, Accept, '
        'X-Debug-Mode, access-token, authorization',
}


def kw_api_route(route=None, **kw):
    routing = {
        'type': 'kw_api',
        'auth': kw.get('auth', 'none'),
        'website': False,
        'csrf': False,
        'save_session': False,
        'readonly': kw.get('readonly', False),
        'methods': kw.get('methods'),
    }
    if kw.get('kw_cors'):
        routing['cors'] = kw['kw_cors'] \
            if isinstance(kw['kw_cors'], str) else '*'
    for key in KW_ROUTING_KEYS:
        if key in kw:
            routing[key] = kw[key]
    return http.route(route=route, **routing)


class KwApiDispatcher(Dispatcher):
    routing_type = 'kw_api'

    @classmethod
    def is_compatible_with(cls, request):
        return True

    def _build_params(self, args):
        # kw: get_http_params() reads httprequest.form/files, which would
        # otherwise consume the body stream before ctx.parse_body() reads
        # it; caching get_data() first makes form parsing reuse the cached
        # bytes instead of draining the stream, so parse_body() still sees
        # the full raw body. Only reached from dispatch() on the normal
        # (non-early-error) path, after check_content_length() already
        # rejected an oversized body in pre_dispatch, so no attempt is
        # made to buffer a body larger than max_content_length.
        self.request.httprequest.get_data(cache=True)
        return dict(self.request.get_http_params(), **args)

    # pylint: disable=missing-return
    def pre_dispatch(self, rule, args):
        super().pre_dispatch(rule, args)
        # kw: cheap and unconditional so it is available to every
        # early-error path (handle_error, post-dispatch hooks such as
        # utm's) even when the request body is never parsed below; the
        # expensive form/body parsing (_build_params) is deferred to
        # dispatch() on the normal path only
        self.request.params = dict(args)
        routing = rule.endpoint.routing
        self.ctx = KwApiContext(self.request, routing)
        self._early_error = None
        self._endpoint_error = None
        try:
            self.ctx.check_content_length()
            self.ctx.apply_lang()
            if not routing.get('kw_defer_log'):
                self.ctx.begin_log()
            if not routing.get('kw_dynamic_auth'):
                # kw: rate limit first, so anonymous requests are limited
                self.ctx.enforce_rate_limit()
                self.ctx.require_token()
                self.ctx.require_api_key()
                if not routing.get('kw_defer_log_body'):
                    self.ctx.allow_log_body()
            KwApiAuth.apply_to_env(self.request, self.ctx.auth)
            if not routing.get('kw_dynamic_auth'):
                self.ctx.parse_body()
                self.ctx.parse_pagination(self.request.httprequest.args)
        except KwApiError as e:
            self._early_error = e

    def dispatch(self, endpoint, args):
        if self._early_error:
            return self.ctx.response.from_kw_error(self._early_error)
        try:
            self.request.params = self._build_params(args)
        except HTTPException as e:
            _logger.warning('Failed to parse HTTP params: %s', e)
            return self.ctx.response.error(
                'request_error', 'Failed to parse HTTP params',
                getattr(e, 'code', None) or 400)
        self.request.params['ctx'] = self.ctx
        try:
            # kw: reserved-param check applies to every kw_api route here,
            # not only custom endpoints; scope it down if a route needs
            # to legitimately accept one of RESERVED_QUERY_PARAMS
            reject_reserved_query_params(self.request.params)
            if self.request.db:
                result = self.request.registry['ir.http']._dispatch(endpoint)
            else:
                result = endpoint(**self.request.params)
        except KwApiError as e:
            return self.ctx.response.from_kw_error(e)
        except IntegrityError as e:
            self.request.env.cr.rollback()
            _logger.warning('KwApi integrity error: %s', e)
            return self.ctx.response.error(
                'error', INTEGRITY_ERROR_MESSAGE, 400)
        except UserError as e:
            # raised by the endpoint itself, see _get_integrity_error()
            self._endpoint_error = e
            raise
        if isinstance(result, Response):
            return result
        return self.ctx.response.ok(result)

    def post_dispatch(self, response):
        ctx = getattr(self, 'ctx', None)
        if ctx:
            if ctx.routing.get('kw_cors_headers'):
                for key, value in CORS_HEADERS.items():
                    response.headers[key] = value
            body = ''
            if not ctx.routing.get('kw_log_body', True):
                body = MASK
            elif isinstance(response, Response) \
                    and not response.direct_passthrough:
                body = response.get_data(as_text=True)
            ctx.logger.finish(
                code=response.status_code, response_body=body)
        return super().post_dispatch(response)

    def _get_integrity_error(self, exc):
        """Return the database integrity error behind ``exc``, if any.

        An error of the final flush, after the endpoint has returned, is
        wrapped by Odoo (odoo.service.model.retrying) into a
        ValidationError with the database details in its text. An error
        the endpoint raised itself is not a wrapper, even when it was
        raised from an IntegrityError: its text is meant for the client.
        """
        if isinstance(exc, IntegrityError):
            return exc
        if isinstance(exc, ValidationError) \
                and exc is not getattr(self, '_endpoint_error', None) \
                and isinstance(exc.__cause__, IntegrityError):
            return exc.__cause__
        return None

    def handle_error(self, exc):
        ctx = getattr(self, 'ctx', None)
        responder = ctx.response if ctx else KwApiResponse(self.request.env)
        if isinstance(exc, KwApiError):
            if ctx:
                ctx.logger.finish(
                    code=exc.http_status,
                    error=str(exc.debug_message or exc.user_message))
            return responder.from_kw_error(exc)
        integrity_error = self._get_integrity_error(exc)
        if integrity_error and ctx:
            self.request.env.cr.rollback()
            _logger.warning('KwApi integrity error: %s', integrity_error)
            ctx.logger.finish(code=400, error=repr(integrity_error))
            return responder.error('error', INTEGRITY_ERROR_MESSAGE, 400)
        for exc_classes, code, status in ODOO_EXCEPTION_MAP:
            if isinstance(exc, exc_classes):
                message = str(exc.args[0] if exc.args else exc)
                _logger.warning('KwApi %s: %s', code, message)
                if ctx:
                    ctx.logger.finish(code=status, error=message)
                return responder.error(code, message, status)
        _logger.exception(exc)
        # Any unhandled exception may leave the cursor in an aborted
        # transaction state (e.g. a raw SQL failure); roll back before
        # building the response so the JSON body itself and logger.finish
        # can still run their own queries instead of raising a second,
        # unhandled InFailedSqlTransaction that would leak a raw traceback
        self.request.env.cr.rollback()
        if ctx:
            ctx.logger.finish(code=500, error=repr(exc))
        return responder.error(
            'internal_error', 'Internal Server Error', 500)
