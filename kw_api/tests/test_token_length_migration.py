import logging

from odoo.modules.migration import load_script
from odoo.tests.common import TransactionCase

PARAM = 'kw_api.kw_api_token_length'
SCRIPT = 'kw_api/migrations/18.0.2.6.0/post-migration.py'
SCRIPT_NAME = 'kw_api_post_migration_2_6_0'


class TestTokenLengthMigration(TransactionCase):
    """The 18.0.2.6.0 migration raises a stored token length below the
    new minimum, so that saving the Settings is not refused."""
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.icp = cls.env['ir.config_parameter'].sudo()
        cls.script = load_script(SCRIPT, SCRIPT_NAME)

    def _migrate(self, value):
        """Store the value, run the migration, return the new value and
        the messages of the script."""
        self.icp.search([('key', '=', PARAM)]).unlink()
        if value is not None:
            self.icp.create({'key': PARAM, 'value': value})
        self.env.flush_all()
        with self.assertLogs(SCRIPT_NAME, level='WARNING') as logs:
            # assertLogs needs at least one message
            logging.getLogger(SCRIPT_NAME).warning('start')
            self.script.migrate(self.env.cr, '18.0.2.5.0')
        self.env.invalidate_all()
        self.env.registry.clear_cache()
        param = self.icp.search([('key', '=', PARAM)])
        return param.value, '\n'.join(logs.output)

    def test_small_length_raised_to_minimum(self):
        for value in ('1', '31', '-5'):
            with self.subTest(value=value):
                stored, messages = self._migrate(value)
                self.assertEqual(stored, '32')
                self.assertIn('raised from %s' % value, messages)

    def test_settings_can_be_saved_after_migration(self):
        self._migrate('16')
        self.env['res.config.settings'].create({}).execute()
        self.assertEqual(self.icp.get_param(PARAM), '32')

    def test_sufficient_length_kept(self):
        for value in ('32', '64'):
            with self.subTest(value=value):
                stored, messages = self._migrate(value)
                self.assertEqual(stored, value)
                self.assertNotIn(PARAM, messages)

    def test_non_numeric_length_kept_with_warning(self):
        stored, messages = self._migrate('abc')
        self.assertEqual(stored, 'abc')
        self.assertIn('is not a number', messages)

    def test_unset_length_not_created(self):
        stored, messages = self._migrate(None)
        self.assertFalse(stored)
        self.assertNotIn(PARAM, messages)
