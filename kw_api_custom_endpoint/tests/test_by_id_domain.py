import json
from unittest.mock import patch

from odoo import Command
from odoo.tests.common import HttpCase, tagged
from odoo.tools import mute_logger

RESOLVER_LOGGER = 'odoo.addons.kw_api_custom_endpoint.models.custom_endpoint'


@tagged('-at_install', 'post_install')
class TestByIdDomain(HttpCase):
    """By-id GET, POST and DELETE resolve the target through the endpoint
    domain, and a domain that cannot be used answers a 4xx endpoint_error
    instead of a 500 or a silent write.

    Fixture: one endpoint on res.partner keyed by id, with get, update and
    delete enabled, no api key, no token, legacy superuser execution and
    one changeable field line on name. Three partners: one active and
    admitted by the ref domain, one archived, one active but excluded by
    the ref domain.

    Error bodies are the 2.x shape of KwApiResponse.from_kw_error,
    {"error": {"code": ..., "message": ...}}. ('data_error', 'Wrong ID')
    is what the three by-id searches already raise when nothing resolves;
    ('endpoint_error', 'Endpoint domain is invalid') is what
    get_own_domain() already raises for a domain it cannot use.

    The unusable domain names a field the model does not have, which
    raises on 18.0 and on 19.0 alike. An ill-typed value such as
    ("id", "=", "abc") is deliberately not used: on 19.0 the domain
    optimizer merges two conditions on id into an empty match and never
    reaches the database, so the endpoint would answer 'Wrong ID' and
    the row would prove nothing on that series.
    """

    # Names active, so the implicit active filter is suppressed.
    DOMAIN_WITH_ARCHIVED = '[("active", "in", [True, False])]'

    # Admits p_active, excludes p_excluded.
    DOMAIN_ALLOWED_REF = '[("ref", "=", "BYID-ALLOWED")]'

    # safe_eval cannot parse this one, so get_own_domain() refuses it.
    DOMAIN_MALFORMED = '[('

    # Evaluates fine, but the model has no such field.
    DOMAIN_UNUSABLE = '[("x_no_such_field", "=", 1)]'

    # Evaluates to a tuple, which is not a domain.
    DOMAIN_NOT_A_LIST = '("name", "=", "x")'

    NAME_ACTIVE = 'By-id active'
    NAME_ARCHIVED = 'By-id archived'
    NAME_EXCLUDED = 'By-id excluded'

    def setUp(self):
        super().setUp()
        Partner = self.env['res.partner'].sudo()
        self.p_active = Partner.create({
            'name': self.NAME_ACTIVE, 'ref': 'BYID-ALLOWED'})
        self.p_archived = Partner.create({
            'name': self.NAME_ARCHIVED, 'active': False})
        self.p_excluded = Partner.create({
            'name': self.NAME_EXCLUDED, 'ref': 'BYID-EXCLUDED'})

        model = self.env['ir.model'].sudo().search(
            [('model', '=', 'res.partner')], limit=1)
        name_field = self.env['ir.model.fields'].sudo().search(
            [('model', '=', 'res.partner'), ('name', '=', 'name')], limit=1)
        self.endpoint = self.env['kw.api.custom.endpoint'].sudo().create({
            'name': 'By-id domain',
            'api_name': 'test_by_id_domain',
            'model_id': model.id,
            'model_id_field': 'id',
            'is_paginated': False,
            'is_get_enabled': True,
            'is_update_enabled': True,
            'is_delete_enabled': True,
            'is_api_key_required': False,
            'is_token_required': False,  # nosec B105
            'is_log_enabled': False,
            'respect_acl': False,
            'field_ids': [Command.create({
                'model_field_id': name_field.id,
                'is_changeable': True, })],
        })

    # ---------- requests ----------

    def _url(self, target_id):
        return '/kw_api/custom/%s/%s' % (self.endpoint.api_name, target_id)

    def _get(self, target_id):
        return self.url_open(self._url(target_id))

    def _post(self, target_id, name):
        return self.url_open(
            self._url(target_id),
            data=json.dumps({'name': name}).encode('utf-8'),
            headers={'Content-Type': 'application/json'})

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

    def _assert_served(self, response, partner):
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()['content']['id'], partner.id)

    def _assert_wrong_id(self, response):
        self.assertEqual(response.status_code, 400, response.text)
        body = response.json()
        self.assertEqual(body['error']['code'], 'data_error')
        self.assertEqual(body['error']['message'], 'Wrong ID')

    def _assert_domain_refused(self, response):
        self.assertEqual(response.status_code, 400, response.text)
        body = response.json()
        self.assertEqual(body['error']['code'], 'endpoint_error')
        self.assertEqual(
            body['error']['message'], 'Endpoint domain is invalid')

    # ---------- row 1: domain admits archived, target archived ----------

    def test_01_archived_domain_archived_get(self):
        """Red now: the bare by-id search drops the archived row."""
        self.endpoint.domain = self.DOMAIN_WITH_ARCHIVED
        self._assert_served(
            self._get(self.p_archived.id), self.p_archived)

    def test_01_archived_domain_archived_post(self):
        """Red now: the archived row is never resolved, so never written."""
        self.endpoint.domain = self.DOMAIN_WITH_ARCHIVED
        response = self._post(self.p_archived.id, 'renamed archived')
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(self._db_name(self.p_archived), 'renamed archived')

    def test_01_archived_domain_archived_delete(self):
        """Red now: the archived row is never resolved, so never deleted."""
        self.endpoint.domain = self.DOMAIN_WITH_ARCHIVED
        response = self._delete(self.p_archived.id)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertFalse(self._db_exists(self.p_archived))

    # ---------- row 2: ref domain, target excluded ----------

    def test_02_ref_domain_excluded_get(self):
        """Red now: the excluded row answers 200 with empty content."""
        self.endpoint.domain = self.DOMAIN_ALLOWED_REF
        self._assert_wrong_id(self._get(self.p_excluded.id))

    def test_02_ref_domain_excluded_post(self):
        """Red now: the excluded row is written and answered 200."""
        self.endpoint.domain = self.DOMAIN_ALLOWED_REF
        response = self._post(self.p_excluded.id, 'renamed excluded')
        self._assert_wrong_id(response)
        self.assertEqual(self._db_name(self.p_excluded), self.NAME_EXCLUDED)

    def test_02_ref_domain_excluded_delete(self):
        """Red now: the excluded row is unlinked and answered 200."""
        self.endpoint.domain = self.DOMAIN_ALLOWED_REF
        response = self._delete(self.p_excluded.id)
        self._assert_wrong_id(response)
        self.assertTrue(self._db_exists(self.p_excluded))

    def test_02_ref_domain_allowed_get(self):
        """Control: the same domain still serves the row it admits."""
        self.endpoint.domain = self.DOMAIN_ALLOWED_REF
        self._assert_served(self._get(self.p_active.id), self.p_active)

    # ---------- row 3: no domain, target archived ----------

    def test_03_no_domain_archived_get(self):
        """Guard: no domain never admits an archived row."""
        self._assert_wrong_id(self._get(self.p_archived.id))

    def test_03_no_domain_archived_post(self):
        """Guard: no domain never writes an archived row."""
        response = self._post(self.p_archived.id, 'renamed archived')
        self._assert_wrong_id(response)
        self.assertEqual(self._db_name(self.p_archived), self.NAME_ARCHIVED)

    def test_03_no_domain_archived_delete(self):
        """Guard: no domain never deletes an archived row."""
        response = self._delete(self.p_archived.id)
        self._assert_wrong_id(response)
        self.assertTrue(self._db_exists(self.p_archived))

    # ---------- row 4: no domain, target active ----------

    def test_04_no_domain_active_get(self):
        """Guard: the plain by-id read keeps working."""
        self._assert_served(self._get(self.p_active.id), self.p_active)

    def test_04_no_domain_active_post(self):
        """Guard: the plain by-id update keeps working."""
        response = self._post(self.p_active.id, 'renamed active')
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(self._db_name(self.p_active), 'renamed active')

    def test_04_no_domain_active_delete(self):
        """Guard: the plain by-id delete keeps working."""
        response = self._delete(self.p_active.id)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertFalse(self._db_exists(self.p_active))

    # ---------- row 5: domain that cannot be used ----------

    def test_05_unusable_domain_get(self):
        """Red now: the failure escapes as a 500 internal_error."""
        self.endpoint.domain = self.DOMAIN_UNUSABLE
        with self.assertLogs(RESOLVER_LOGGER, level='WARNING'):
            response = self._get(self.p_active.id)
        self._assert_domain_refused(response)

    def test_05_unusable_domain_post(self):
        """Red now: the failure escapes as a 500 internal_error."""
        self.endpoint.domain = self.DOMAIN_UNUSABLE
        with self.assertLogs(RESOLVER_LOGGER, level='WARNING'):
            response = self._post(self.p_active.id, 'renamed active')
        self._assert_domain_refused(response)
        self.assertEqual(self._db_name(self.p_active), self.NAME_ACTIVE)

    def test_05_unusable_domain_delete(self):
        """Red now: delete ignores the domain and unlinks the row."""
        self.endpoint.domain = self.DOMAIN_UNUSABLE
        with self.assertLogs(RESOLVER_LOGGER, level='WARNING'):
            response = self._delete(self.p_active.id)
        self._assert_domain_refused(response)
        self.assertTrue(self._db_exists(self.p_active))

    # ---------- row 6: domain that cannot be evaluated ----------

    @mute_logger(RESOLVER_LOGGER)
    def test_06_malformed_domain_get(self):
        """Guard: already refused, by get_own_domain() in api_get_data."""
        self.endpoint.domain = self.DOMAIN_MALFORMED
        self._assert_domain_refused(self._get(self.p_active.id))

    @mute_logger(RESOLVER_LOGGER)
    def test_06_malformed_domain_post(self):
        """Red now: refused only after the write, which is kept."""
        self.endpoint.domain = self.DOMAIN_MALFORMED
        response = self._post(self.p_active.id, 'renamed active')
        self._assert_domain_refused(response)
        self.assertEqual(self._db_name(self.p_active), self.NAME_ACTIVE)

    @mute_logger(RESOLVER_LOGGER)
    def test_06_malformed_domain_delete(self):
        """Red now: delete never reads the domain and unlinks the row."""
        self.endpoint.domain = self.DOMAIN_MALFORMED
        response = self._delete(self.p_active.id)
        self._assert_domain_refused(response)
        self.assertTrue(self._db_exists(self.p_active))

    # ---------- rows 7 and 8: DELETE with no id at all ----------

    def _ref_endpoint(self, api_name, target, **vals):
        """An endpoint on res.partner keyed on the char field ref.

        ref is empty on a plain new partner, so a no-id DELETE resolves
        [("ref", "=", False)] and unlinks whatever the search returns
        first. The domain pins the endpoint to target, so a resolve that
        should never happen has no legitimate row to reach.
        """
        model = self.env['ir.model'].sudo().search(
            [('model', '=', 'res.partner')], limit=1)
        return self.env['kw.api.custom.endpoint'].sudo().create(dict({
            'name': api_name,
            'api_name': api_name,
            'model_id': model.id,
            'model_id_field': 'ref',
            'domain': '[("name", "=", "%s")]' % target.name,
            'is_api_key_required': False,
            'is_token_required': False,  # nosec B105
            'is_log_enabled': False,
            'respect_acl': False,
        }, **vals))

    def _delete_without_id(self, endpoint):
        return self.opener.delete(
            '%s/kw_api/custom/%s' % (self.base_url(), endpoint.api_name),
            timeout=12)

    def test_07_delete_without_id_on_char_key(self):
        """Red now: [("ref", "=", False)] resolves and a row is unlinked.

        Which row the bare search returns depends on partner ordering, and
        delete()'s catch-all reports a refused unlink as 'Wrong ID' too,
        so the probe is what makes the failure visible: a no-id DELETE
        must call res.partner.unlink on nothing at all.
        """
        target = self.env['res.partner'].sudo().create({
            'name': 'By-id no ref'})
        self.assertFalse(target.ref)
        endpoint = self._ref_endpoint(
            'test_by_id_ref_delete', target, is_delete_enabled=True)
        unlinked = []
        partner_cls = type(self.env['res.partner'])
        real_unlink = partner_cls.unlink

        def probe_unlink(partner_self):
            unlinked.extend(partner_self.ids)
            return real_unlink(partner_self)

        with patch.object(partner_cls, 'unlink', probe_unlink):
            response = self._delete_without_id(endpoint)
        self._assert_wrong_id(response)
        self.assertFalse(unlinked)
        self.assertTrue(self._db_exists(target))

    def test_08_delete_without_id_on_function_kind(self):
        """Red now: the endpoint function runs before anything resolves.

        The probe is patched onto the res.partner pool class, which the
        request thread resolves through the same registry in this same
        process, so getattr(model, response_function) finds it. An empty
        calls list is the direct evidence that it never ran.
        """
        target = self.env['res.partner'].sudo().create({
            'name': 'By-id no ref fn'})
        endpoint = self._ref_endpoint(
            'test_by_id_ref_function', target, is_delete_enabled=True,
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

    # ---------- row 9: domain that is not a domain at all ----------

    def test_09_non_list_domain_get(self):
        """A domain that evaluates to a tuple cannot be a domain.

        The resolver raises while it combines the two conditions, which
        is the TypeError half of what it catches.
        """
        self.endpoint.domain = self.DOMAIN_NOT_A_LIST
        with self.assertLogs(RESOLVER_LOGGER, level='WARNING'):
            response = self._get(self.p_active.id)
        self._assert_domain_refused(response)

    def test_09_non_list_domain_delete(self):
        """The same domain refuses a DELETE and keeps the row."""
        self.endpoint.domain = self.DOMAIN_NOT_A_LIST
        with self.assertLogs(RESOLVER_LOGGER, level='WARNING'):
            response = self._delete(self.p_active.id)
        self._assert_domain_refused(response)
        self.assertTrue(self._db_exists(self.p_active))

    # ---------- row 10: delete disabled on the endpoint ----------

    def _assert_delete_forbidden(self, response):
        self.assertEqual(response.status_code, 403, response.text)
        self.assertEqual(response.json()['error']['code'], 'forbidden')

    def test_10_delete_disabled_with_id(self):
        """A disabled delete refuses a DELETE by id and keeps the row."""
        self.endpoint.is_delete_enabled = False
        response = self._delete(self.p_active.id)
        self._assert_delete_forbidden(response)
        self.assertTrue(self._db_exists(self.p_active))

    def test_10_delete_disabled_without_id(self):
        """A disabled delete refuses a no-id DELETE too.

        The permission check must not depend on an id being present: a
        no-id DELETE used to skip it and reach delete() anyway.
        """
        target = self.env['res.partner'].sudo().create({
            'name': 'By-id delete disabled'})
        endpoint = self._ref_endpoint(
            'test_by_id_ref_delete_disabled', target,
            is_delete_enabled=False)
        response = self._delete_without_id(endpoint)
        self._assert_delete_forbidden(response)
        self.assertTrue(self._db_exists(target))
