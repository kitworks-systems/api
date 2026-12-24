from types import SimpleNamespace

from odoo.exceptions import AccessError, ValidationError
from odoo.tests.common import TransactionCase

from odoo.addons.kw_api.core.exceptions import KwApiError

ENDPOINT_LOGGER = 'odoo.addons.kw_api_custom_endpoint.models.custom_endpoint'


class TestPrivilegedEndpointLock(TransactionCase):
    """An endpoint that runs with elevated rights (respect_acl disabled or
    a run-as user) can be changed or deleted, together with its field
    lines and their default values, only by System administrators. The
    same applies to an endpoint such an endpoint uses as a data endpoint.
    A function endpoint never calls a private method."""
    def setUp(self):
        super().setUp()
        self.model = self.env['ir.model'].sudo().search(
            [('model', '=', 'res.partner')], limit=1)
        Fields = self.env['ir.model.fields'].sudo()
        self.name_field = Fields.search(
            [('model', '=', 'res.partner'), ('name', '=', 'name')], limit=1)
        self.category_field = Fields.search(
            [('model', '=', 'res.partner'), ('name', '=', 'category_id')],
            limit=1)
        self.parent_field = Fields.search(
            [('model', '=', 'res.partner'), ('name', '=', 'parent_id')],
            limit=1)
        self.api_admin = self._make_user(
            'lock_api_admin', ['kw_api.group_kw_api_admin'])
        self.system_user = self._make_user(
            'lock_system', ['kw_api.group_kw_api_admin', 'base.group_system'])
        run_as = self.env['res.users'].sudo().create({
            'name': 'Lock run as', 'login': 'lock_run_as'})
        self.legacy = self._make_endpoint('lock_legacy', respect_acl=False)
        self.run_as = self._make_endpoint(
            'lock_run_as', run_as_user_id=run_as.id)
        self.regular = self._make_endpoint('lock_regular')

    def _make_user(self, login, group_xmlids):
        return self.env['res.users'].sudo().create({
            'name': login, 'login': login,
            'groups_id': [(6, 0, [
                self.env.ref(g).id for g in group_xmlids])],
        })

    def _make_endpoint(self, api_name, **extra):
        vals = {
            'name': api_name, 'api_name': api_name,
            'model_id': self.model.id,
            'field_ids': [
                (0, 0, {'model_field_id': self.name_field.id}),
                (0, 0, {'model_field_id': self.category_field.id})],
        }
        vals.update(extra)
        return self.env['kw.api.custom.endpoint'].sudo().create(vals)

    def _as_api_admin(self, records):
        return records.with_user(self.api_admin)

    def _use_as_data_endpoint(self, user_endpoint, data_endpoint):
        """Make user_endpoint read parent_id through data_endpoint."""
        return self.env['kw.api.custom.endpoint.field'].sudo().create({
            'endpoint_id': user_endpoint.id,
            'model_field_id': self.parent_field.id,
            'data_endpoint_id': data_endpoint.id})

    def _assert_locked(self, endpoint):
        as_admin = self._as_api_admin(endpoint)
        with self.assertRaises(AccessError):
            as_admin.write({'name': 'Renamed'})
        with self.assertRaises(AccessError):
            as_admin.unlink()

    def _category_line(self, endpoint):
        return endpoint.field_ids.filtered(
            lambda f: f.model_field_id == self.category_field)

    # --- endpoint ---

    def test_api_admin_cannot_change_privileged_endpoint(self):
        for endpoint in (self.legacy, self.run_as):
            with self.assertRaises(AccessError):
                self._as_api_admin(endpoint).write({
                    'is_token_required': False})  # nosec B105

    def test_api_admin_cannot_delete_privileged_endpoint(self):
        for endpoint in (self.legacy, self.run_as):
            with self.assertRaises(AccessError):
                self._as_api_admin(endpoint).unlink()

    def test_api_admin_can_change_regular_endpoint(self):
        self._as_api_admin(self.regular).write({'name': 'Renamed'})
        self.assertEqual(self.regular.name, 'Renamed')
        self._as_api_admin(self.regular).unlink()
        self.assertFalse(self.regular.exists())

    def test_system_user_can_change_privileged_endpoint(self):
        self.legacy.with_user(self.system_user).write({'name': 'Renamed'})
        self.assertEqual(self.legacy.name, 'Renamed')
        self.run_as.with_user(self.system_user).unlink()
        self.assertFalse(self.run_as.exists())

    # --- data endpoint of a privileged endpoint ---

    def test_api_admin_cannot_change_used_data_endpoint(self):
        for user_endpoint in (self.legacy, self.run_as):
            with self.subTest(user_endpoint=user_endpoint.api_name):
                used = self._make_endpoint(
                    'used_by_%s' % user_endpoint.api_name)
                self._use_as_data_endpoint(user_endpoint, used)
                self._assert_locked(used)

    def test_api_admin_cannot_change_lines_of_used_data_endpoint(self):
        self._use_as_data_endpoint(self.legacy, self.regular)
        Line = self._as_api_admin(self.env['kw.api.custom.endpoint.field'])
        with self.assertRaises(AccessError):
            Line.create({
                'endpoint_id': self.regular.id,
                'model_field_id': self.name_field.id})
        line = self._as_api_admin(self.regular.field_ids[:1])
        with self.assertRaises(AccessError):
            line.write({'is_changeable': False})
        with self.assertRaises(AccessError):
            line.unlink()
        Default = self._as_api_admin(
            self.env['kw.api.custom.endpoint.field.default.m2m'])
        with self.assertRaises(AccessError):
            Default.create({'field_id': self._category_line(self.regular).id})

    def test_api_admin_cannot_change_endpoint_used_through_chain(self):
        middle = self._make_endpoint('lock_middle')
        self._use_as_data_endpoint(self.legacy, middle)
        self._use_as_data_endpoint(middle, self.regular)
        self._assert_locked(self.regular)

    def test_archived_privileged_endpoint_still_locks(self):
        self._use_as_data_endpoint(self.legacy, self.regular)
        self.legacy.active = False
        self._assert_locked(self.regular)

    def test_cycle_of_regular_endpoints_not_locked(self):
        other = self._make_endpoint('lock_cycle')
        self._use_as_data_endpoint(self.regular, other)
        self._use_as_data_endpoint(other, self.regular)
        self._as_api_admin(self.regular).write({'name': 'Renamed'})
        self.assertEqual(self.regular.name, 'Renamed')

    def test_cycle_used_by_privileged_endpoint_locked(self):
        other = self._make_endpoint('lock_cycle')
        self._use_as_data_endpoint(self.regular, other)
        self._use_as_data_endpoint(other, self.regular)
        self._use_as_data_endpoint(self.legacy, other)
        self._assert_locked(self.regular)

    def test_api_admin_can_change_endpoint_using_privileged_one(self):
        line = self._use_as_data_endpoint(self.regular, self.legacy)
        self._as_api_admin(self.regular).write({'name': 'Renamed'})
        self.assertEqual(self.regular.name, 'Renamed')
        self._as_api_admin(line).write({'is_changeable': False})
        self.assertFalse(line.is_changeable)

    def test_system_user_and_superuser_can_change_used_endpoint(self):
        self._use_as_data_endpoint(self.legacy, self.regular)
        self.regular.with_user(self.system_user).write({'name': 'System'})
        self.assertEqual(self.regular.name, 'System')
        self._as_api_admin(self.regular).sudo().write({'name': 'Superuser'})
        self.assertEqual(self.regular.name, 'Superuser')

    # --- values from default_* context keys ---

    def _create_as_api_admin(self, api_name='lock_context', **context):
        return self._as_api_admin(
            self.env['kw.api.custom.endpoint']).with_context(
                **context).create({
                    'name': 'From context', 'api_name': api_name,
                    'model_id': self.model.id})

    def test_api_admin_cannot_set_restricted_default_from_context(self):
        for key, value in (
                ('default_respect_acl', False),
                ('default_run_as_user_id', self.run_as.run_as_user_id.id),
                ('default_code_snippet', 'result = {}')):
            with self.subTest(key=key), self.assertRaises(AccessError):
                self._create_as_api_admin(api_name=key, **{key: value})

    def test_api_admin_can_create_endpoint_with_standard_values(self):
        endpoint = self._create_as_api_admin().sudo()
        self.assertTrue(endpoint.respect_acl)
        self.assertFalse(endpoint.run_as_user_id)
        self.assertFalse(endpoint.code_snippet)

    def test_api_admin_cannot_set_eval_source_from_context(self):
        Line = self._as_api_admin(self.env['kw.api.custom.endpoint.field'])
        vals = {'endpoint_id': self.regular.id,
                'model_field_id': self.name_field.id}
        with self.assertRaises(AccessError):
            Line.with_context(default_eval_source='record.name').create(vals)
        self.assertTrue(Line.create(vals).exists())

    def test_api_admin_cannot_add_line_from_context(self):
        Line = self._as_api_admin(self.env['kw.api.custom.endpoint.field'])
        vals = {'model_field_id': self.name_field.id}
        with self.assertRaises(AccessError):
            Line.with_context(
                default_endpoint_id=self.legacy.id).create(vals)
        line = Line.with_context(
            default_endpoint_id=self.regular.id).create(vals)
        self.assertEqual(line.endpoint_id, self.regular)

    def test_api_admin_cannot_add_default_from_context(self):
        Default = self._as_api_admin(
            self.env['kw.api.custom.endpoint.field.default.m2m'])
        with self.assertRaises(AccessError):
            Default.with_context(default_field_id=self._category_line(
                self.legacy).id).create({})
        line = self._category_line(self.regular)
        default = Default.with_context(default_field_id=line.id).create({})
        self.assertEqual(default.field_id, line)

    # --- field lines ---

    def test_api_admin_cannot_change_lines_of_privileged_endpoint(self):
        Line = self._as_api_admin(self.env['kw.api.custom.endpoint.field'])
        with self.assertRaises(AccessError):
            Line.create({
                'endpoint_id': self.legacy.id,
                'model_field_id': self.name_field.id})
        line = self._as_api_admin(self.legacy.field_ids[:1])
        with self.assertRaises(AccessError):
            line.write({'is_changeable': False})
        with self.assertRaises(AccessError):
            line.unlink()

    def test_api_admin_cannot_move_line_to_privileged_endpoint(self):
        line = self._as_api_admin(self.regular.field_ids[:1])
        with self.assertRaises(AccessError):
            line.write({'endpoint_id': self.legacy.id})

    def test_api_admin_can_change_lines_of_regular_endpoint(self):
        line = self._as_api_admin(self.regular.field_ids[:1])
        line.write({'is_changeable': False})
        self.assertFalse(line.is_changeable)
        line.unlink()
        self.assertFalse(line.exists())

    # --- default many2many values ---

    def test_api_admin_cannot_add_default_to_privileged_endpoint(self):
        Default = self._as_api_admin(
            self.env['kw.api.custom.endpoint.field.default.m2m'])
        with self.assertRaises(AccessError):
            Default.create({'field_id': self._category_line(self.legacy).id})

    def test_api_admin_can_add_default_to_regular_endpoint(self):
        Default = self._as_api_admin(
            self.env['kw.api.custom.endpoint.field.default.m2m'])
        default = Default.create(
            {'field_id': self._category_line(self.regular).id})
        self.assertTrue(default.exists())

    def _make_default(self, endpoint):
        return self.env[
            'kw.api.custom.endpoint.field.default.m2m'].sudo().create(
                {'field_id': self._category_line(endpoint).id})

    def test_api_admin_cannot_change_default_of_privileged_endpoint(self):
        default = self._as_api_admin(self._make_default(self.legacy))
        with self.assertRaises(AccessError):
            default.write({'sequence': 99})
        with self.assertRaises(AccessError):
            default.unlink()

    def test_api_admin_cannot_move_default_to_privileged_endpoint(self):
        default = self._as_api_admin(self._make_default(self.regular))
        with self.assertRaises(AccessError):
            default.write({'field_id': self._category_line(self.legacy).id})

    def test_api_admin_can_change_default_of_regular_endpoint(self):
        default = self._as_api_admin(self._make_default(self.regular))
        default.write({'sequence': 99})
        self.assertEqual(default.sequence, 99)
        default.unlink()
        self.assertFalse(default.exists())

    # --- response_function ---

    def test_private_response_function_refused_on_save(self):
        with self.assertRaises(ValidationError):
            self.regular.write({
                'kind': 'function', 'response_function': '_private'})

    def test_public_response_function_allowed(self):
        self.regular.write({
            'kind': 'function', 'response_function': 'search_count'})
        self.assertEqual(self.regular.response_function, 'search_count')

    def test_private_response_function_refused_on_call(self):
        # a private name saved before this check existed
        self.regular.kind = 'function'
        self.env.cr.execute(
            "UPDATE kw_api_custom_endpoint SET response_function = %s "
            "WHERE id = %s", ('_read', self.regular.id))
        self.env.invalidate_all()
        ctx = SimpleNamespace(auth=SimpleNamespace(user=False), data={})
        with self.assertLogs(ENDPOINT_LOGGER, level='WARNING') as logs, \
                self.assertRaises(KwApiError) as err:
            self.regular.response(ctx)
        self.assertEqual(err.exception.code, 'endpoint_error')
        self.assertIn('is private', logs.output[0])
