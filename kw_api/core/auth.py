import logging

from ..tools import credential_hash, str2bool

_logger = logging.getLogger(__name__)


class AuthContext:

    def __init__(self, user=None, token=None, api_key=None, ip=None):
        self.user = user
        self.token = token
        self.api_key = api_key
        self.ip = ip

    @property
    def is_token_valid(self):
        return bool(self.token) and not self.token.is_expired

    @property
    def is_api_key_valid(self):
        return bool(self.api_key) and bool(self.ip)

    @property
    def login(self):
        if self.user:
            return self.user.login
        if self.api_key:
            return self.api_key.name
        return ''

    @classmethod
    def anonymous(cls):
        return cls()


class KwApiAuth:

    @staticmethod
    def extract_credentials(httprequest, env):
        bearer = (httprequest.headers.get('Authorization') or '')
        bearer = bearer.replace('Bearer', '').strip()
        token_candidate = bearer
        api_key_candidate = bearer
        accept_legacy = str2bool(env['ir.config_parameter'].sudo().get_param(
            'kw_api.accept_legacy_headers', 'True'))
        if accept_legacy:
            token_candidate = (
                httprequest.headers.get('access_token') or '').strip() \
                or bearer
            api_key_candidate = (
                httprequest.headers.get('api_key') or '').strip() \
                or bearer
        return token_candidate, api_key_candidate

    @classmethod
    def resolve(cls, request, routing):
        env = request.env
        ctx = AuthContext.anonymous()
        token_candidate, api_key_candidate = cls.extract_credentials(
            request.httprequest, env)
        if routing.get('kw_token') and token_candidate:
            token = env['kw.api.token'].sudo().search(
                [('name', '=', credential_hash(token_candidate))], limit=1)
            if token and not token.is_expired \
                    and token.user_id.active \
                    and not token.user_id.share:
                ctx.token = token
                ctx.user = token.user_id
        if routing.get('kw_api_key') and api_key_candidate:
            key = env['kw.api.key'].sudo().search(
                [('api_key_hash', '=', credential_hash(api_key_candidate))],
                limit=1)
            if key:
                ip = request.httprequest.environ.get('REMOTE_ADDR')
                allowed = not key.is_ip_required \
                    or ip in key.allowed_ip_ids.mapped('ip')
                if allowed:
                    ctx.api_key = key
                    ctx.ip = ip
        return ctx

    @staticmethod
    def apply_to_env(request, auth):
        if auth.user:
            request.update_env(user=auth.user.id)
