from unittest.mock import patch

from odoo.exceptions import ValidationError
from odoo.tests.common import TransactionCase

from odoo.addons.kw_api.models import api_token
from odoo.addons.kw_api.models.api_token import MIN_TOKEN_BYTES

PARAM = 'kw_api.kw_api_token_length'
TOKEN_LOGGER = 'odoo.addons.kw_api.models.api_token'  # nosec B105


class TestTokenLength(TransactionCase):
    """A token is generated from at least MIN_TOKEN_BYTES random bytes,
    whatever the setting says, and the setting refuses smaller values."""
    def setUp(self):
        super().setUp()
        self.icp = self.env['ir.config_parameter'].sudo()
        self.Token = self.env['kw.api.token']

    def _bytes_used(self):
        with patch.object(api_token.os, 'urandom',
                          wraps=api_token.os.urandom) as urandom:
            self.Token.generate_token_string()
        return urandom.call_args.args[0]

    def test_small_value_raised_to_minimum(self):
        for value in ('1', '-5'):
            self.icp.set_param(PARAM, value)
            with self.assertLogs(TOKEN_LOGGER, level='WARNING'):
                self.assertEqual(self._bytes_used(), MIN_TOKEN_BYTES, value)

    def test_bigger_value_kept(self):
        self.icp.set_param(PARAM, '64')
        self.assertEqual(self._bytes_used(), 64)

    def test_unset_or_invalid_value_uses_default(self):
        for value in ('', 'abc'):
            self.icp.set_param(PARAM, value)
            self.assertEqual(
                self._bytes_used(), api_token.DEFAULT_TOKEN_BYTES, value)

    def test_settings_refuse_small_length(self):
        with self.assertRaises(ValidationError):
            self.env['res.config.settings'].create(
                {'kw_api_token_length': MIN_TOKEN_BYTES - 1})

    def test_settings_accept_minimum(self):
        settings = self.env['res.config.settings'].create(
            {'kw_api_token_length': MIN_TOKEN_BYTES})
        settings.execute()
        self.assertEqual(self.icp.get_param(PARAM), str(MIN_TOKEN_BYTES))
