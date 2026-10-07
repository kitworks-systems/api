from odoo.tests.common import TransactionCase, new_test_user, tagged

# secrets.token_urlsafe(120) encodes 120 bytes as base64url: 160 chars
API_KEY_LENGTH = 160


@tagged('-at_install', 'post_install')
class TestApiKeyCreate(TransactionCase):

    def test_create_single_dict(self):
        """A single-dict create generates a key and ignores a given one."""
        rec = self.env['kw.api.key'].create({
            'name': 'Single', 'code': 'single',
            'api_key': 'caller-value', })
        self.assertEqual(len(rec), 1)
        self.assertEqual(len(rec.api_key), API_KEY_LENGTH)
        self.assertNotEqual(rec.api_key, 'caller-value')

    def test_create_batch(self):
        """Every record of a batch gets its own generated key."""
        recs = self.env['kw.api.key'].create([
            {'name': 'Batch 1', 'code': 'batch-1', },
            {'name': 'Batch 2', 'code': 'batch-2',
             'api_key': 'caller-value', }, ])
        self.assertEqual(len(recs), 2)
        self.assertEqual(
            [len(x) for x in recs.mapped('api_key')],
            [API_KEY_LENGTH] * len(recs))
        self.assertEqual(len(set(recs.mapped('api_key'))), len(recs))
        self.assertNotIn('caller-value', recs.mapped('api_key'))


@tagged('-at_install', 'post_install')
class TestApiTokenCreate(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.user_a = new_test_user(cls.env, login='kw_api_user_a')
        cls.user_b = new_test_user(cls.env, login='kw_api_user_b')

    def _set_one_token_per_user(self, enabled):
        """Store the parameter the way res.config.settings does.

        A checked Boolean is written as the string 'True'; unchecking it
        deletes the parameter row, so get_param then answers False.
        """
        self.env['ir.config_parameter'].sudo().set_param(
            'kw_api.kw_api_one_token_per_user',
            'True' if enabled else False)

    def test_one_token_per_user_replaces_previous(self):
        """Enabled: a new token drops the owner's token and nobody else's."""
        self._set_one_token_per_user(True)
        token_model = self.env['kw.api.token']
        other = token_model.create({'user_id': self.user_b.id, })
        first = token_model.create({'user_id': self.user_a.id, })
        second = token_model.create({'user_id': self.user_a.id, })
        self.assertFalse(first.exists())
        self.assertEqual(
            token_model.search([('user_id', '=', self.user_a.id)]), second)
        self.assertEqual(
            token_model.search([('user_id', '=', self.user_b.id)]), other)

    def test_one_token_per_user_disabled_keeps_both(self):
        """Disabled: both tokens of one user stay alive."""
        self._set_one_token_per_user(False)
        token_model = self.env['kw.api.token']
        first = token_model.create({'user_id': self.user_a.id, })
        second = token_model.create({'user_id': self.user_a.id, })
        self.assertEqual(
            token_model.search([('user_id', '=', self.user_a.id)]),
            first + second)

    def test_batch_create_keeps_records_of_the_same_call(self):
        """A create call never unlinks a record created by that call."""
        self._set_one_token_per_user(True)
        recs = self.env['kw.api.token'].create([
            {'user_id': self.user_a.id, },
            {'user_id': self.user_a.id, }, ])
        self.assertEqual(len(recs), 2)
        self.assertEqual(recs.exists(), recs)

    def test_batch_create_for_two_users(self):
        """A batch spanning two users creates one live token each."""
        self._set_one_token_per_user(True)
        recs = self.env['kw.api.token'].create([
            {'user_id': self.user_a.id, },
            {'user_id': self.user_b.id, }, ])
        self.assertEqual(recs.exists(), recs)
        self.assertEqual(recs.mapped('user_id'), self.user_a + self.user_b)
        self.assertEqual(len(set(recs.mapped('name'))), len(recs))
