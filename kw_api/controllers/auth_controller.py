import logging

import odoo
from odoo import http, _
from odoo.exceptions import AccessDenied
from odoo.http import request

from ..core.dispatcher import kw_api_route
from ..core.exceptions import KwApiError

_logger = logging.getLogger(__name__)


class AuthController(http.Controller):

    @kw_api_route(route=['/kw_api/auth/token'], methods=['POST'],
                  kw_log_body=False, )
    def kw_api_auth_token_post(self, ctx, **kw):
        login = ctx.get_data_param_by_name('login', str)
        password = ctx.get_data_param_by_name('password', str)
        users = request.env['res.users'].sudo()
        user = users.search([('login', '=', login)], limit=1)
        try:
            with users._assert_can_auth(user=login):
                if not user or not user.active or not password:
                    # kw: priv __obj__ use, revisit if core adds dummy_verify
                    # odoo core's CryptContext wrapper (res_users.py)
                    # only proxies hash/identify/verify/
                    # verify_and_update, omitting passlib's
                    # dummy_verify (needed here for a constant-time
                    # check on missing login/password); getattr falls
                    # back to the context itself because odoo's own
                    # test harness (odoo/tests/common.py) patches
                    # _crypt_context to return a raw passlib
                    # CryptContext, which has no __obj__
                    crypt_context = users._crypt_context()
                    raw_crypt_context = getattr(
                        crypt_context, '__obj__', crypt_context)
                    raw_crypt_context.dummy_verify()
                    raise AccessDenied()
                credential = {
                    'login': user.login, 'password': password,
                    'type': 'password', }
                user.with_user(user)._check_credentials(
                    credential, {'interactive': False})
                if user.share:
                    _logger.info(
                        'API token refused for portal/public user %r',
                        login)
                    raise AccessDenied()
        except AccessDenied as e:
            raise KwApiError('auth_error', 'Wrong login / password', e)
        except Exception as e:
            _logger.warning(
                'Unexpected error during authentication for login %r',
                login, exc_info=True)
            raise KwApiError('auth_error', 'Wrong login / password', e)
        env = odoo.api.Environment(
            request.env.cr, user.id, request.env.context)
        env['res.users.log'].sudo().create({})
        token = request.env['kw.api.token'].sudo().create({'user_id': user.id})
        plain = token.update_token(both=True)
        return ctx.response.ok(token.kw_api_get_record_value(plain=plain))

    @kw_api_route(route='/kw_api/auth/token/refresh', methods=['POST'],
                  kw_log_body=False, )
    def kw_api_auth_token_refresh_post(self, ctx, **kw):
        refresh_token = ctx.get_data_param_by_name('refreshToken', str)
        token = request.env['kw.api.token'].sudo(
        ).get_by_refresh_token(refresh_token)
        plain = token.update_token(both=True)
        return ctx.response.ok(token.kw_api_get_record_value(plain=plain))

    @kw_api_route(route='/kw_api/auth/token', methods=['DELETE'],
                  kw_token=True, )
    def kw_api_auth_token_delete(self, ctx, **kw):
        ctx.auth.token.unlink()
        return ctx.response.ok({
            'code': '',
            'message': _('Token has been successfully deleted')})
