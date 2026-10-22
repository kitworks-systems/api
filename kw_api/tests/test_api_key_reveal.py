from odoo.tests.common import TransactionCase

from odoo.addons.kw_api.tools import credential_hash


class TestApiKeyReveal(TransactionCase):

    def setUp(self):
        super().setUp()
        self.key = self.env['kw.api.key'].create({
            'name': 'reveal key', 'code': 'reveal_key',
            'is_ip_required': False})

    def test_action_generate_api_key_returns_plain_via_context(self):
        action = self.key.action_generate_api_key()
        self.assertEqual(action.get('res_model'), 'kw.api.key.reveal')
        self.assertEqual(action.get('target'), 'new')
        plain = action.get('context', {}).get('default_key_plain')
        self.assertTrue(plain, 'plain key must be passed via context')
        self.assertEqual(self.key.api_key_hash, credential_hash(plain))

    def test_reveal_wizard_has_no_table(self):
        # since 20.0 abstract models can not be instantiated with new(),
        # so the wizard is a regular model without table (_auto=False)
        reveal_model = self.env['kw.api.key.reveal']
        self.assertFalse(reveal_model._abstract)
        self.assertFalse(reveal_model._transient)
        self.assertFalse(reveal_model._auto)

    def test_reveal_table_does_not_exist_in_db(self):
        self.env.cr.execute("SELECT to_regclass('kw_api_key_reveal')")
        table = self.env.cr.fetchone()[0]
        self.assertIsNone(
            table,
            'kw_api_key_reveal must not have a backing table; plaintext '
            'key must never be persisted')

    def test_reveal_wizard_can_be_populated_from_context(self):
        action = self.key.action_generate_api_key()
        plain = action['context']['default_key_plain']
        reveal = self.env['kw.api.key.reveal'].with_context(
            **action['context']).new({})
        self.assertEqual(reveal.key_plain, plain)
