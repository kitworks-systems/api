from odoo.exceptions import AccessError
from odoo.tests.common import TransactionCase


class TestFieldSecurityAccess(TransactionCase):

    def setUp(self):
        super().setUp()
        self.model = self.env['ir.model'].sudo().search(
            [('model', '=', 'kw.api.test.compute')], limit=1)
        self.name_field = self.env['ir.model.fields'].sudo().search(
            [('model', '=', 'kw.api.test.compute'),
             ('name', '=', 'name')], limit=1)
        self.admin_only_user = self._make_user(
            'sec_admin_only', ['kw_api.group_kw_api_admin'])
        self.system_user = self._make_user(
            'sec_system', ['kw_api.group_kw_api_admin', 'base.group_system'])
        self.other_user = self.env['res.users'].sudo().create({
            'name': 'Run as target', 'login': 'sec_run_as_target'})
        self._seq = 0

    def _make_user(self, login, group_xmlids):
        return self.env['res.users'].sudo().create({
            'name': login, 'login': login,
            'groups_id': [(6, 0, [
                self.env.ref(g).id for g in group_xmlids])],
        })

    def _api_name(self, prefix):
        self._seq += 1
        return '%s_%s' % (prefix, self._seq)

    def _base_vals(self, prefix, **extra):
        vals = {
            'name': 'Sec endpoint %s' % prefix,
            'api_name': self._api_name(prefix),
            'model_id': self.model.id,
        }
        vals.update(extra)
        return vals

    # --- BLOCKER-1: code_snippet is gated on base.group_system ---

    def test_admin_only_cannot_create_code_endpoint_with_snippet(self):
        Endpoint = self.env['kw.api.custom.endpoint'].with_user(
            self.admin_only_user)
        with self.assertRaises(AccessError):
            Endpoint.create(self._base_vals(
                'sec_code_create', kind='code',
                code_snippet="result = {'payload': {}}"))

    def test_admin_only_cannot_write_code_snippet(self):
        endpoint = self.env['kw.api.custom.endpoint'].sudo().create(
            self._base_vals('sec_code_write', kind='code'))
        with self.assertRaises(AccessError):
            endpoint.with_user(self.admin_only_user).write({
                'code_snippet': "result = {'payload': {}}"})

    def test_admin_only_can_create_code_endpoint_without_snippet(self):
        Endpoint = self.env['kw.api.custom.endpoint'].with_user(
            self.admin_only_user)
        endpoint = Endpoint.create(
            self._base_vals('sec_code_empty', kind='code'))
        self.assertTrue(endpoint)

    def test_system_user_can_create_code_endpoint_with_snippet(self):
        Endpoint = self.env['kw.api.custom.endpoint'].with_user(
            self.system_user)
        endpoint = Endpoint.create(self._base_vals(
            'sec_code_system', kind='code',
            code_snippet="result = {'payload': {}}"))
        self.assertEqual(
            endpoint.sudo().code_snippet, "result = {'payload': {}}")

    # --- BLOCKER-1: eval_source is gated on base.group_system ---

    def test_admin_only_cannot_set_eval_source_via_nested_create(self):
        Endpoint = self.env['kw.api.custom.endpoint'].with_user(
            self.admin_only_user)
        with self.assertRaises(AccessError):
            Endpoint.create(self._base_vals(
                'sec_eval_nested',
                field_ids=[(0, 0, {
                    'model_field_id': self.name_field.id,
                    'kind': 'eval',
                    'eval_source': 'record.name',
                })]))

    def test_admin_only_cannot_write_eval_source(self):
        endpoint = self.env['kw.api.custom.endpoint'].sudo().create(
            self._base_vals(
                'sec_eval_write',
                field_ids=[(0, 0, {
                    'model_field_id': self.name_field.id,
                    'kind': 'eval'})]))
        field = endpoint.field_ids
        with self.assertRaises(AccessError):
            field.with_user(self.admin_only_user).write({
                'eval_source': 'record.name'})

    def test_system_user_can_set_eval_source(self):
        Endpoint = self.env['kw.api.custom.endpoint'].with_user(
            self.system_user)
        endpoint = Endpoint.create(self._base_vals(
            'sec_eval_system',
            field_ids=[(0, 0, {
                'model_field_id': self.name_field.id,
                'kind': 'eval',
                'eval_source': 'record.name'})]))
        self.assertEqual(
            endpoint.field_ids.sudo().eval_source, 'record.name')

    # --- BLOCKER-2: respect_acl / run_as_user_id gated on group_system ---

    def test_admin_only_cannot_disable_respect_acl_on_create(self):
        Endpoint = self.env['kw.api.custom.endpoint'].with_user(
            self.admin_only_user)
        with self.assertRaises(AccessError):
            Endpoint.create(self._base_vals(
                'sec_acl_create', respect_acl=False))

    def test_admin_only_cannot_disable_respect_acl_on_write(self):
        endpoint = self.env['kw.api.custom.endpoint'].sudo().create(
            self._base_vals('sec_acl_write'))
        with self.assertRaises(AccessError):
            endpoint.with_user(self.admin_only_user).write({
                'respect_acl': False})

    def test_admin_only_cannot_set_run_as_user_on_create(self):
        Endpoint = self.env['kw.api.custom.endpoint'].with_user(
            self.admin_only_user)
        with self.assertRaises(AccessError):
            Endpoint.create(self._base_vals(
                'sec_run_create', run_as_user_id=self.other_user.id))

    def test_admin_only_cannot_set_run_as_user_on_write(self):
        endpoint = self.env['kw.api.custom.endpoint'].sudo().create(
            self._base_vals('sec_run_write'))
        with self.assertRaises(AccessError):
            endpoint.with_user(self.admin_only_user).write({
                'run_as_user_id': self.other_user.id})

    def test_system_user_can_toggle_security_fields(self):
        Endpoint = self.env['kw.api.custom.endpoint'].with_user(
            self.system_user)
        endpoint = Endpoint.create(self._base_vals(
            'sec_run_system', respect_acl=False,
            run_as_user_id=self.other_user.id))
        self.assertFalse(endpoint.sudo().respect_acl)
        self.assertEqual(endpoint.sudo().run_as_user_id, self.other_user)

    def test_run_as_user_domain_excludes_share_and_root(self):
        portal_user = self.env['res.users'].sudo().create({
            'name': 'Portal', 'login': 'sec_portal_user',
            'groups_id': [(6, 0, [
                self.env.ref('base.group_portal').id])],
        })
        self.assertTrue(portal_user.share)
        endpoint = self.env['kw.api.custom.endpoint'].sudo().create(
            self._base_vals('sec_run_domain'))
        endpoint.with_user(self.system_user).write({
            'run_as_user_id': portal_user.id})
        self.assertEqual(endpoint.sudo().run_as_user_id, portal_user)
