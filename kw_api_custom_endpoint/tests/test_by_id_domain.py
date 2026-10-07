import json
from unittest.mock import patch

from odoo import Command
from odoo.tests.common import HttpCase, tagged
from odoo.tools import mute_logger

RESOLVER_LOGGER = 'odoo.addons.kw_api_custom_endpoint.models.custom_endpoint'


@tagged('-at_install', 'post_install')
class TestByIdDomain(HttpCase):
    """By-id GET, POST and DELETE on a custom endpoint resolve the target
    through the endpoint domain and answer 400 when nothing resolves.

    Fixture: one endpoint on res.partner keyed by id, with GET, update and
    delete enabled, no key or token, and one changeable field line on name.
    Three partners: active, archived, and an active one whose name starts
    with ZZ so an excluding domain can name it. One id that exists nowhere.
    """

    DOMAIN_WITH_ARCHIVED = '[("active", "in", [True, False])]'
    DOMAIN_EXCLUDING_ZZ = '[("name", "not ilike", "ZZ%")]'
    DOMAIN_MALFORMED = '[('
    DOMAIN_BAD_SQL = '[("id", "=", "abc")]'

    def setUp(self):
        super().setUp()
        Partner = self.env['res.partner']
        self.p_active = Partner.create({'name': 'By-id active'})
        self.p_archived = Partner.create({
            'name': 'By-id archived', 'active': False})
        self.p_excluded = Partner.create({'name': 'ZZ by-id excluded'})
        # the three rows above were created last, so no higher id exists
        self.unknown_id = max(
            self.p_active.id, self.p_archived.id, self.p_excluded.id) + 1000

        model = self.env['ir.model'].search(
            [('model', '=', 'res.partner')], limit=1)
        name_field = self.env['ir.model.fields'].search(
            [('model', '=', 'res.partner'), ('name', '=', 'name')], limit=1)
        self.endpoint = self.env['kw.api.custom.endpoint'].create({
            'name': 'By-id domain',
            'api_name': 'by_id_domain',
            'model_id': model.id,
            'model_id_field': 'id',
            'is_get_enabled': True,
            'is_update_enabled': True,
            'is_delete_enabled': True,
            'is_api_key_required': False,
            'field_ids': [Command.create({
                'model_field_id': name_field.id,
                'is_changeable': True, })],
        })

    # ---------- requests ----------

    def _url(self, target_id):
        return f'/kw_api/custom/{self.endpoint.api_name}/{target_id}'

    def _get(self, target_id):
        return self.url_open(self._url(target_id))

    def _post(self, target_id, name):
        return self.url_open(
            self._url(target_id),
            data=json.dumps({'name': name}).encode('utf-8'),
            headers={'Content-Type': 'application/json'},
        )

    def _delete(self, target_id):
        return self.opener.delete(
            self.base_url() + self._url(target_id), timeout=12)

    # ---------- database state ----------

    def _db_name(self, partner):
        self.env.invalidate_all()
        return partner.name

    def _db_exists(self, partner):
        return bool(partner.exists())

    # ---------- assertions ----------

    def _assert_get_echoes(self, response, partner):
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['content']['id'], partner.id)

    def _assert_wrong_id(self, response):
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()['error']['message'], 'Wrong ID')

    def _assert_wrong_settings(self, response):
        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.json()['error']['message'], 'Wrong Settings')

    def _assert_rejected(self, response):
        self.assertEqual(response.status_code, 400)

    def _assert_post_written(self, response, partner, name):
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self._db_name(partner), name)

    def _assert_post_not_written(self, response, partner, original_name):
        self._assert_rejected(response)
        self.assertEqual(self._db_name(partner), original_name)

    def _assert_delete_gone(self, response, partner):
        self.assertEqual(response.status_code, 200)
        self.assertFalse(self._db_exists(partner))

    def _assert_delete_kept(self, response, partner):
        self._assert_rejected(response)
        self.assertTrue(self._db_exists(partner))

    # ---------- row 1: domain admits archived, target active ----------

    def test_01_with_archived_domain_active_get(self):
        self.endpoint.domain = self.DOMAIN_WITH_ARCHIVED
        self._assert_get_echoes(self._get(self.p_active.id), self.p_active)

    def test_01_with_archived_domain_active_post(self):
        self.endpoint.domain = self.DOMAIN_WITH_ARCHIVED
        self._assert_post_written(
            self._post(self.p_active.id, 'renamed active'),
            self.p_active, 'renamed active')

    def test_01_with_archived_domain_active_delete(self):
        self.endpoint.domain = self.DOMAIN_WITH_ARCHIVED
        self._assert_delete_gone(
            self._delete(self.p_active.id), self.p_active)

    # ---------- row 2: domain admits archived, target archived ----------

    def test_02_with_archived_domain_archived_get(self):
        self.endpoint.domain = self.DOMAIN_WITH_ARCHIVED
        self._assert_get_echoes(
            self._get(self.p_archived.id), self.p_archived)

    def test_02_with_archived_domain_archived_post(self):
        self.endpoint.domain = self.DOMAIN_WITH_ARCHIVED
        self._assert_post_written(
            self._post(self.p_archived.id, 'renamed archived'),
            self.p_archived, 'renamed archived')

    def test_02_with_archived_domain_archived_delete(self):
        self.endpoint.domain = self.DOMAIN_WITH_ARCHIVED
        self._assert_delete_gone(
            self._delete(self.p_archived.id), self.p_archived)

    # ---------- row 3: no domain, target active ----------

    def test_03_no_domain_active_get(self):
        self._assert_get_echoes(self._get(self.p_active.id), self.p_active)

    def test_03_no_domain_active_post(self):
        self._assert_post_written(
            self._post(self.p_active.id, 'renamed active'),
            self.p_active, 'renamed active')

    def test_03_no_domain_active_delete(self):
        self._assert_delete_gone(
            self._delete(self.p_active.id), self.p_active)

    # ---------- row 4: no domain, target archived ----------

    def test_04_no_domain_archived_get(self):
        self._assert_wrong_id(self._get(self.p_archived.id))

    def test_04_no_domain_archived_post(self):
        self._assert_post_not_written(
            self._post(self.p_archived.id, 'renamed archived'),
            self.p_archived, 'By-id archived')

    def test_04_no_domain_archived_delete(self):
        self._assert_delete_kept(
            self._delete(self.p_archived.id), self.p_archived)

    # ---------- row 5: excluding domain, target excluded ----------

    def test_05_excluding_domain_excluded_get(self):
        self.endpoint.domain = self.DOMAIN_EXCLUDING_ZZ
        self._assert_wrong_id(self._get(self.p_excluded.id))

    def test_05_excluding_domain_excluded_post(self):
        self.endpoint.domain = self.DOMAIN_EXCLUDING_ZZ
        self._assert_post_not_written(
            self._post(self.p_excluded.id, 'renamed excluded'),
            self.p_excluded, 'ZZ by-id excluded')

    def test_05_excluding_domain_excluded_delete(self):
        self.endpoint.domain = self.DOMAIN_EXCLUDING_ZZ
        self._assert_delete_kept(
            self._delete(self.p_excluded.id), self.p_excluded)

    # ---------- row 6: target unknown ----------

    def test_06_unknown_get(self):
        self._assert_wrong_id(self._get(self.unknown_id))

    def test_06_unknown_post(self):
        self._assert_wrong_id(self._post(self.unknown_id, 'renamed unknown'))

    def test_06_unknown_delete(self):
        self._assert_wrong_id(self._delete(self.unknown_id))

    # ---------- row 7: domain that cannot be evaluated ----------

    def test_07_malformed_domain_active_get(self):
        self.endpoint.domain = self.DOMAIN_MALFORMED
        with self.assertLogs(RESOLVER_LOGGER, level='WARNING'):
            response = self._get(self.p_active.id)
        self._assert_wrong_settings(response)

    def test_07_malformed_domain_active_post(self):
        self.endpoint.domain = self.DOMAIN_MALFORMED
        with self.assertLogs(RESOLVER_LOGGER, level='WARNING'):
            response = self._post(self.p_active.id, 'renamed active')
        self._assert_wrong_settings(response)
        self.assertEqual(self._db_name(self.p_active), 'By-id active')

    def test_07_malformed_domain_active_delete(self):
        self.endpoint.domain = self.DOMAIN_MALFORMED
        with self.assertLogs(RESOLVER_LOGGER, level='WARNING'):
            response = self._delete(self.p_active.id)
        self._assert_wrong_settings(response)
        self.assertTrue(self._db_exists(self.p_active))

    # ---------- rows 8 to 10: DELETE with no id at all ----------

    def _ref_endpoint(self, api_name, target, **vals):
        """An endpoint on res.partner keyed on the char field ``ref``.

        ``ref`` is empty on a plain new partner, so a no-id call resolves
        [("ref", "=", False)]. The domain pins that to ``target``, so a
        resolve that should never happen cannot reach an unrelated row
        and the outcome does not depend on search ordering.
        """
        model = self.env['ir.model'].search(
            [('model', '=', 'res.partner')], limit=1)
        return self.env['kw.api.custom.endpoint'].create(dict({
            'name': api_name,
            'api_name': api_name,
            'model_id': model.id,
            'model_id_field': 'ref',
            'domain': f'[("name", "=", "{target.name}")]',
            'is_api_key_required': False,
        }, **vals))

    def _delete_without_id(self, endpoint):
        return self.opener.delete(
            f'{self.base_url()}/kw_api/custom/{endpoint.api_name}',
            timeout=12)

    def test_08_delete_disabled_without_id(self):
        """A no-id DELETE on a delete-disabled endpoint is forbidden."""
        target = self.env['res.partner'].create({'name': 'By-id no ref'})
        self.assertFalse(target.ref)
        endpoint = self._ref_endpoint(
            'by_id_ref_no_delete', target, is_delete_enabled=False)
        response = self._delete_without_id(endpoint)
        self.assertEqual(response.status_code, 403)
        self.assertEqual(
            response.json()['error']['message'], '403: Delete forbidden')
        self.assertTrue(self._db_exists(target))

    def test_09_delete_enabled_without_id(self):
        """A no-id DELETE resolves nothing even when delete is allowed."""
        target = self.env['res.partner'].create({'name': 'By-id no ref ok'})
        self.assertFalse(target.ref)
        endpoint = self._ref_endpoint(
            'by_id_ref_delete', target, is_delete_enabled=True)
        self._assert_wrong_id(self._delete_without_id(endpoint))
        self.assertTrue(self._db_exists(target))

    def test_10_function_kind_delete_without_id(self):
        """A no-id DELETE answers before the endpoint function runs.

        The probe is patched onto the res.partner pool class, which the
        request thread resolves through the same registry in this same
        process, so ``getattr(model.sudo(), response_function)`` finds
        it. An empty ``calls`` is the direct evidence of non-execution.
        """
        target = self.env['res.partner'].create({'name': 'By-id no ref fn'})
        endpoint = self._ref_endpoint(
            'by_id_ref_function', target, is_delete_enabled=True,
            kind='function', response_function='kw_api_probe')
        calls = []

        def probe(partner_self, **kw):
            calls.append(kw)
            return partner_self.browse()

        with patch.object(
                type(self.env['res.partner']), 'kw_api_probe', probe,
                create=True):
            response = self._delete_without_id(endpoint)
        self._assert_wrong_id(response)
        self.assertFalse(calls)
        self.assertTrue(self._db_exists(target))

    # ---------- row 11: domain that cannot be queried ----------

    @mute_logger('odoo.sql_db')
    def test_11_sql_domain_active_get(self):
        self.endpoint.domain = self.DOMAIN_BAD_SQL
        with self.assertLogs(RESOLVER_LOGGER, level='WARNING'):
            response = self._get(self.p_active.id)
        self._assert_wrong_settings(response)

    @mute_logger('odoo.sql_db')
    def test_11_sql_domain_active_post(self):
        self.endpoint.domain = self.DOMAIN_BAD_SQL
        with self.assertLogs(RESOLVER_LOGGER, level='WARNING'):
            response = self._post(self.p_active.id, 'renamed active')
        self._assert_wrong_settings(response)
        self.assertEqual(self._db_name(self.p_active), 'By-id active')

    @mute_logger('odoo.sql_db')
    def test_11_sql_domain_active_delete(self):
        self.endpoint.domain = self.DOMAIN_BAD_SQL
        with self.assertLogs(RESOLVER_LOGGER, level='WARNING'):
            response = self._delete(self.p_active.id)
        self._assert_wrong_settings(response)
        self.assertTrue(self._db_exists(self.p_active))
