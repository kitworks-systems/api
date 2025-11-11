import time
from odoo import http
from odoo.addons.kw_api.controllers.controller_base import kw_api_wrapper


class KwApiLogTimeController(http.Controller):
    @http.route(
        '/kw_api/test/log_time',
        type='json', auth='none', csrf=False, methods=['POST']
    )
    @kw_api_wrapper(token=False)
    def log_time(self, kw_api=None, delay=2, **kw):
        time.sleep(delay)
        return {'ok': True, 'delay': delay}
