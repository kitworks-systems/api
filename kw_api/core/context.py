import json
import logging
from datetime import timedelta

from odoo import fields, _
from odoo.addons.kw_mixin.models.datetime_extract import (
    mining_date, mining_datetime, )

from ..tools import credential_hash, str2bool
from .auth import KwApiAuth
from .exceptions import KwApiError
from .logger import KwApiLogger
from .response import KwApiResponse

_logger = logging.getLogger(__name__)

SENSITIVE_HEADERS = ('authorization', 'access_token', 'api_key', 'cookie')
MASK = '***'
BODY_NOT_STORED = (
    '<not stored: the body is kept only for a completed request that '
    'passed the access checks>')

# Keyword arguments the internal search plumbing (kw.api.alien.api_search /
# api_search_count, see kw_api/models/mixin.py) passes explicitly. Clients
# supplying any of these as query params would otherwise collide with the
# explicit keyword when forwarded via **kw, so they are reserved and
# rejected at the request boundary instead of being silently merged.
RESERVED_QUERY_PARAMS = (
    'limit', 'offset', 'order', 'model_name', 'domain', 'user',
)

# Postgres bigint upper bound. pageIndex/pageSize (and their product, used
# as the SQL OFFSET, see kw_api_custom_endpoint's
# offset=ctx.page_index * ctx.page_size) all end up as bigint columns in a
# LIMIT/OFFSET clause; a value beyond this reaches psycopg2 as
# NumericValueOutOfRange (HTTP 500) instead of a clean 400. This is a
# technical ceiling dictated by the Postgres column type, not a product
# page-size cap -- no upper bound is enforced below this.
PG_BIGINT_MAX = 2 ** 63 - 1


def mask_headers(headers):
    masked = {}
    for key, value in headers.items():
        if key.lower().replace('-', '_') in SENSITIVE_HEADERS and value:
            masked[key] = credential_hash(value)[:8] + MASK
        else:
            masked[key] = value
    return masked


def reject_reserved_query_params(params):
    """Raise a 400 KwApiError if ``params`` carries any reserved key.

    Called from every kw_api request entry point that forwards raw
    client-supplied params downstream (kw_api/core/dispatcher.py and the
    kw_api_custom_endpoint controller), so the collision described in
    RESERVED_QUERY_PARAMS's docstring can never reach the search layer.
    """
    for key in RESERVED_QUERY_PARAMS:
        if key in params:
            raise KwApiError(
                'request_error',
                '"%s" is a reserved parameter used internally for '
                'search/pagination; use pageSize/pageIndex for '
                'pagination instead' % key,
                'reserved query param: %s' % key)


class KwApiContext:

    def __init__(self, request, routing):
        self.request = request
        self.routing = dict(routing)
        self.auth = KwApiAuth.resolve(request, routing)
        self.logger = KwApiLogger.from_ref(
            request.env,
            routing.get('kw_log_source', 'kw_api.log_source_api'))
        self.response = KwApiResponse(request.env)
        self.data = {}
        self.page_index = 0
        self.page_size = 100

    def check_content_length(self):
        """Reject an oversized body before any of it is read into memory.

        ``httprequest.content_length`` only parses the ``Content-Length``
        header, it never touches the request stream, so this check is
        free to run before build_log_vals()/parse_body()/get_http_params()
        -- all of which buffer the body -- so a client declaring a body
        larger than the configured limit gets a clean 413 instead of
        being buffered first.
        """
        httprequest = self.request.httprequest
        max_length = httprequest.max_content_length
        length = httprequest.content_length
        if max_length is not None and length is not None \
                and length > max_length:
            raise KwApiError(
                'request_error', _('Request body is too large'),
                'content-length %s exceeds max_content_length %s' % (
                    length, max_length),
                http_status=413)

    def build_log_vals(self):
        httprequest = self.request.httprequest
        log_body = self.routing.get('kw_log_body', True)
        body = httprequest.get_data(as_text=True) if log_body else MASK
        if log_body:
            # PostgreSQL refuses text with NUL characters
            body = self._truncate_body(body.replace('\x00', ''))
        return {
            'name': httprequest.url,
            'method': httprequest.method,
            'headers': mask_headers(httprequest.headers),
            'params': dict(httprequest.args),
            'request_body': body,
            'login': self.auth.login,
            'ip': httprequest.remote_addr or '',
        }

    def begin_log(self):
        """Create the log row without the request body. The body is held
        back and written when the request finishes, and only if it passed
        the rate limit and authentication checks (allow_log_body): a
        rejected anonymous request cannot fill the log with its body."""
        vals = self.build_log_vals()
        body = vals.get('request_body')
        if body and body != MASK:
            vals['request_body'] = BODY_NOT_STORED
            self.logger.pending_request_body = body
        self.logger.begin(vals)

    def allow_log_body(self, allowed=True):
        self.logger.request_body_allowed = allowed

    def _truncate_body(self, body):
        source = self.logger.source
        if not body or not source or not source.body_text_log_limit:
            return body
        # kw: one cap pre/post-auth, split if full audit body needed
        limit = source.body_text_log_limit * 1024
        return body[:limit] if len(body) > limit else body

    def apply_lang(self):
        env = self.request.env
        header_name = env['ir.config_parameter'].sudo().get_param(
            'kw_api.kw_api_update_lang_param_name')
        if not header_name:
            return
        header_value = self.request.httprequest.headers.get(header_name, '')
        if not header_value:
            return
        lang = env['res.lang'].sudo().search(
            [('iso_code', '=', header_value[:2])], limit=1)
        if not lang:
            return
        self.request.update_context(lang=lang.code)
        update_user_lang = str2bool(
            env['ir.config_parameter'].sudo().get_param(
                'kw_api.kw_api_update_lang_from_header'))
        if update_user_lang and self.auth.user \
                and self.auth.user.lang != lang.code:
            self.auth.user.sudo().lang = lang.code

    def parse_body(self):
        if not self.routing.get('kw_get_json', True):
            return
        raw = self.request.httprequest.get_data(as_text=True) or ''
        if not raw:
            self.data = {}
            return
        try:
            self.data = json.loads(raw)
        except ValueError as e:
            raise KwApiError('request_error', 'JSON is invalid', str(e))
        if isinstance(self.data, dict) \
                and isinstance(self.data.get('params'), dict):
            _logger.warning(
                'Legacy JSON-RPC style body params detected on %s; '
                'since 18.0.2.0.0 body params are not merged into '
                'endpoint kwargs', self.request.httprequest.path)

    def parse_pagination(self, params):
        if not self.routing.get('kw_paginate'):
            return
        try:
            page_index = int(params.get('pageIndex', self.page_index))
            page_size = int(params.get('pageSize', self.page_size))
        except (TypeError, ValueError) as e:
            raise KwApiError('data_error', 'Wrong pagination params', str(e))
        if page_index < 0:
            raise KwApiError(
                'data_error',
                'Wrong pagination params: pageIndex must be >= 0',
                'pageIndex=%s' % page_index)
        if page_size < 1:
            raise KwApiError(
                'data_error',
                'Wrong pagination params: pageSize must be >= 1',
                'pageSize=%s' % page_size)
        if page_index > PG_BIGINT_MAX or page_size > PG_BIGINT_MAX:
            raise KwApiError(
                'data_error',
                'Wrong pagination params: pageIndex/pageSize must not '
                'exceed %s' % PG_BIGINT_MAX,
                'pageIndex=%s pageSize=%s' % (page_index, page_size))
        if page_index * page_size > PG_BIGINT_MAX:
            raise KwApiError(
                'data_error',
                'Wrong pagination params: pageIndex * pageSize (used as '
                'the SQL OFFSET) must not exceed %s' % PG_BIGINT_MAX,
                'pageIndex=%s pageSize=%s' % (page_index, page_size))
        self.page_index = page_index
        self.page_size = page_size

    def enforce_rate_limit(self):
        source = self.logger.source
        if not source or not self.logger.enabled:
            return
        checks = []
        key = self.auth.api_key
        if key and key.rate_limit_per_minute:
            checks.append(
                (key.rate_limit_per_minute, [('login', '=', key.name)]))
        ip = self.request.httprequest.remote_addr
        if source.rate_limit_per_minute and ip:
            checks.append(
                (source.rate_limit_per_minute, [('ip', '=', ip)]))
        if not checks:
            return
        since = fields.Datetime.now() - timedelta(minutes=1)
        log_model = self.request.env['kw.http.request.log'].sudo()
        for limit, extra_domain in checks:
            count = log_model.search_count(
                [('log_source_id', '=', source.id),
                 ('create_date', '>=', since)] + extra_domain)
            if count > limit:
                raise KwApiError(
                    'rate_limit', _('Too Many Requests'),
                    'rate limit exceeded', http_status=429)

    def require_token(self):
        if self.routing.get('kw_token') and not self.auth.is_token_valid:
            raise KwApiError(
                'auth_error', _('No token were given or given wrong one'),
                'not token or wrong', http_status=401)

    def require_api_key(self):
        if self.routing.get('kw_api_key') and not self.auth.is_api_key_valid:
            raise KwApiError(
                'auth_error',
                _('No API-key were given or given wrong one '
                  'or not allowed request source ip'),
                'not api-key or wrong or not allowed ip', http_status=401)

    @staticmethod
    def get_param_by_name(data, param, data_type=None, required_type=False):
        if param not in data:
            raise KwApiError(
                'data_error', '"{}" is missing'.format(param),
                '"{}" not in data'.format(param))
        if data_type == 'date':
            if not required_type and not data[param]:
                return False
            try:
                return mining_date(data[param])
            except Exception as e:
                raise KwApiError(
                    'data_error', '"{}" is not {}'.format(param, data_type), e)
        elif data_type == 'datetime':
            if not required_type and not data[param]:
                return False
            try:
                return mining_datetime(data[param])
            except Exception as e:
                raise KwApiError(
                    'data_error', '"{}" is not {}'.format(param, data_type), e)
        elif data_type and str(data_type.__name__) in ['int', 'str', 'float']:
            try:
                return data_type(data[param])
            except Exception as e:
                raise KwApiError(
                    'data_error', '"{}" is not {}'.format(param, data_type), e)
        return data[param]

    def get_data_param_by_name(self, param, data_type=None):
        return self.get_param_by_name(self.data, param, data_type)

    def get_fields_by_name(self, data, field_list):
        result = {}
        for obj in field_list:
            if obj[1] in data:
                if len(obj) > 2:
                    result[obj[0]] = \
                        self.get_param_by_name(data, obj[1], obj[2])
                else:
                    result[obj[0]] = self.get_param_by_name(data, obj[1])
        return result

    def get_data_fields_by_name(self, field_list):
        return self.get_fields_by_name(self.data, field_list)

    @staticmethod
    def remove_unchanged_param(obj, data, field_list=None):
        result = {}
        if not field_list:
            field_list = list(data.keys())
        for f in field_list:
            if hasattr(obj, f) and f in data:
                x2many_cls = (fields.Many2many, fields.One2many)
                if isinstance(obj._fields.get(f), x2many_cls):
                    if getattr(obj, f).ids != data[f]:
                        result[f] = [(6, 0, data[f])]
                    continue
                if isinstance(obj._fields.get(f), fields.Many2one):
                    if hasattr(getattr(obj, f), 'id'):
                        if getattr(obj, f).id != data[f]:
                            result[f] = data[f]
                    else:
                        if getattr(obj, f) != data[f]:
                            result[f] = data[f]
                    continue
                date_cls = ['date', 'datetime', ]
                if str(type(getattr(obj, f)).__name__) in date_cls:
                    if str(data[f]) != str(getattr(obj, f)):
                        result[f] = data[f]
                elif data[f] != getattr(obj, f):
                    result[f] = data[f]
        return result
