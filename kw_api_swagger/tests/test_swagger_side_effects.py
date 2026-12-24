from unittest.mock import patch

from odoo.tests import tagged
from odoo.tests.common import HttpCase


@tagged('post_install', '-at_install')
class TestSwaggerSideEffects(HttpCase):
    """The spec is built from the endpoint settings only: it never runs an
    endpoint (no data read with superuser rights, no load on the server)
    and writes no API log rows."""
    def setUp(self):
        super().setUp()
        model = self.env['ir.model'].sudo().search(
            [('model', '=', 'res.partner')], limit=1)
        name_field = self.env['ir.model.fields'].sudo().search(
            [('model', '=', 'res.partner'), ('name', '=', 'name')], limit=1)
        self.env['kw.api.custom.endpoint'].sudo().create({
            'name': 'Side effects', 'api_name': 'test_swagger_side_effects',
            'model_id': model.id, 'is_log_enabled': True,
            'field_ids': [(0, 0, {'model_field_id': name_field.id})],
        })
        self.authenticate('admin', 'admin')

    def test_spec_does_not_run_endpoints_or_log(self):
        Log = self.env['kw.http.request.log'].sudo()
        logs_before = Log.search_count([])
        endpoint_cls = type(self.env['kw.api.custom.endpoint'])
        with patch.object(endpoint_cls, 'response',
                          side_effect=AssertionError('endpoint was run')) \
                as response:
            resp = self.url_open('/kw_api/swagger/swagger.json')
        self.assertEqual(resp.status_code, 200, resp.text)
        self.assertIn('/kw_api/custom/test_swagger_side_effects',
                      resp.json()['paths'])
        response.assert_not_called()
        self.assertEqual(Log.search_count([]), logs_before)
