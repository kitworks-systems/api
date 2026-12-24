import logging

from odoo import fields

_logger = logging.getLogger(__name__)


class KwApiLogger:

    def __init__(self, env, source):
        self.env = env
        self.source = source
        self.log_id = False
        # kw: the request body is written on finish(), and only when the
        # request passed authentication (see KwApiContext.begin_log)
        self.pending_request_body = None
        self.request_body_allowed = False

    @classmethod
    def from_ref(cls, env, ref='kw_api.log_source_api'):
        source = env.ref(ref, raise_if_not_found=False)
        return cls(env, source.sudo() if source else source)

    @classmethod
    def from_source(cls, env, source):
        return cls(env, source.sudo() if source else source)

    @property
    def enabled(self):
        return bool(self.source) and self.source.active \
            and self.source.is_log_enabled

    def begin(self, vals):
        if not self.enabled:
            return False
        try:
            self.log_id = self.source.sudo().create_log(vals)
        except Exception as e:
            _logger.warning('kw_api log create failed: %s', e)
        return self.log_id

    def update(self, vals):
        if not self.log_id:
            return
        try:
            self.source.sudo().update_log(self.log_id, vals)
        except Exception as e:
            _logger.warning('kw_api log update failed: %s', e)

    def finish(self, code=None, response_body='', error=''):
        vals = {
            'code': str(code) if code is not None else '',
            'response_body': response_body,
            'error': error,
            'process_time': fields.Datetime.now(), }
        for key in ('response_body', 'error'):
            # PostgreSQL refuses text with NUL characters
            if isinstance(vals[key], str):
                vals[key] = vals[key].replace('\x00', '')
        if self.request_body_allowed and self.pending_request_body:
            vals['request_body'] = self.pending_request_body
        self.update(vals)
