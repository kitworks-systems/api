from types import SimpleNamespace
from unittest.mock import patch

from odoo import SUPERUSER_ID
from odoo.tests.common import TransactionCase

from odoo.addons.kw_api_custom_endpoint.models import custom_endpoint

ENDPOINT_LOGGER = 'odoo.addons.kw_api_custom_endpoint.models.custom_endpoint'


class TestSuperuserWarning(TransactionCase):
    """An endpoint that runs as superuser (respect_acl disabled, no run-as
    user) is reported in the log once per database and process; others are
    not."""
    def setUp(self):
        super().setUp()
        custom_endpoint._SUPERUSER_WARNED_ENDPOINT_IDS.clear()
        self.addCleanup(custom_endpoint._SUPERUSER_WARNED_ENDPOINT_IDS.clear)
        model = self.env['ir.model'].sudo().search(
            [('model', '=', 'res.partner')], limit=1)
        self.endpoint = self.env['kw.api.custom.endpoint'].sudo().create({
            'name': 'Superuser warning',
            'api_name': 'test_superuser_warning',
            'model_id': model.id,
            'respect_acl': False,
        })
        self.ctx = SimpleNamespace(auth=SimpleNamespace(user=False))

    def test_superuser_endpoint_warned_once(self):
        with self.assertLogs(ENDPOINT_LOGGER, level='WARNING') as logs:
            self.assertEqual(
                self.endpoint.api_user_id(self.ctx), SUPERUSER_ID)
        self.assertIn('test_superuser_warning', logs.output[0])
        with self.assertNoLogs(ENDPOINT_LOGGER, level='WARNING'):
            self.endpoint.api_user_id(self.ctx)

    def test_same_id_in_other_database_warned(self):
        with patch.object(self.env.cr, 'dbname', 'other_database'), \
                self.assertLogs(ENDPOINT_LOGGER, level='WARNING'):
            self.endpoint.api_user_id(self.ctx)
        with self.assertLogs(ENDPOINT_LOGGER, level='WARNING') as logs:
            self.endpoint.api_user_id(self.ctx)
        self.assertIn('test_superuser_warning', logs.output[0])

    def test_respect_acl_endpoint_not_warned(self):
        self.endpoint.respect_acl = True
        with self.assertNoLogs(ENDPOINT_LOGGER, level='WARNING'):
            self.endpoint.api_user_id(self.ctx)

    def test_run_as_user_endpoint_not_warned(self):
        self.endpoint.run_as_user_id = self.env.ref('base.user_admin')
        with self.assertNoLogs(ENDPOINT_LOGGER, level='WARNING'):
            self.endpoint.api_user_id(self.ctx)
