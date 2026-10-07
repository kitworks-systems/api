from odoo.tests.common import TransactionCase

from odoo.addons.kw_api.tools import credential_hash


class TestApiKeyCreate(TransactionCase):
    """Creating a kw.api.key stores no key material.

    A key gets its value only from _generate_api_key(), which stores the
    hash plus a four-dots-four preview and returns the plaintext once, so
    a freshly created record carries neither api_key nor api_key_hash.
    """

    def setUp(self):
        super().setUp()
        self.key = self.env['kw.api.key'].create({
            'name': 'create key', 'code': 'create_key',
            'is_ip_required': False})

    def test_create_stores_no_key_material(self):
        self.assertFalse(
            self.key.api_key,
            'create() must not store a key in the preview field')
        self.assertFalse(
            self.key.api_key_hash,
            'create() must not store a usable key hash')

    def test_generate_stores_hash_and_preview_only(self):
        plain = self.key._generate_api_key()
        self.assertEqual(self.key.api_key_hash, credential_hash(plain))
        # _key_preview: first four characters, '...', last four
        self.assertEqual(
            self.key.api_key, '%s...%s' % (plain[:4], plain[-4:]))
