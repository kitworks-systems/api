import base64
import json

from psycopg2 import IntegrityError

from odoo.tests.common import TransactionCase
from odoo.tools import mute_logger

ENDPOINT_LOGGER = 'odoo.addons.kw_api_custom_endpoint.models.custom_endpoint'


class TestExportImport(TransactionCase):

    def setUp(self):
        super().setUp()
        self.partner_model = self.env['ir.model'].sudo().search(
            [('model', '=', 'res.partner')], limit=1)
        self.compute_model = self.env['ir.model'].sudo().search(
            [('model', '=', 'kw.api.test.compute')], limit=1)
        partner_name = self.env['ir.model.fields'].sudo().search(
            [('model', '=', 'res.partner'), ('name', '=', 'name')], limit=1)
        name_field = self.env['ir.model.fields'].sudo().search(
            [('model', '=', 'kw.api.test.compute'),
             ('name', '=', 'name')], limit=1)
        partner_field = self.env['ir.model.fields'].sudo().search(
            [('model', '=', 'kw.api.test.compute'),
             ('name', '=', 'partner_id')], limit=1)
        Endpoint = self.env['kw.api.custom.endpoint'].sudo()
        self.partner_ep = Endpoint.create({
            'name': 'Partner EP', 'api_name': 'exp_partner',
            'model_id': self.partner_model.id, 'is_log_enabled': False,
            'field_ids': [(0, 0, {'model_field_id': partner_name.id,
                                  'is_searchable': True})]})
        self.main_ep = Endpoint.create({
            'name': 'Main EP', 'api_name': 'exp_main',
            'model_id': self.compute_model.id, 'is_log_enabled': False,
            'is_create_enabled': True, 'rate_limit_per_minute': 7,
            'request_schema': '{"type": "object"}',
            'field_ids': [
                (0, 0, {'model_field_id': name_field.id,
                        'is_searchable': True}),
                (0, 0, {'model_field_id': partner_field.id,
                        'is_searchable': True,
                        'data_endpoint_id': self.partner_ep.id})]})

    def _api_admin(self):
        return self.env['res.users'].sudo().create({
            'name': 'exp_admin_only', 'login': 'exp_admin_only',
            'groups_id': [(6, 0, [
                self.env.ref('kw_api.group_kw_api_admin').id])],
        })

    def _import_as_api_admin(self, entries):
        return self.env['kw.api.custom.endpoint'].with_user(
            self._api_admin())._kw_import_endpoints(entries)

    def _export(self, records):
        action = records.action_export_json()
        attachment = self.env['ir.attachment'].browse(
            int(action['url'].split('/')[3].split('?')[0]))
        return json.loads(base64.b64decode(attachment.datas).decode('utf-8'))

    def test_export_shape(self):
        data = self._export(self.main_ep)
        self.assertEqual(len(data), 1)
        entry = data[0]
        self.assertEqual(entry['api_name'], 'exp_main')
        self.assertEqual(entry['model'], 'kw.api.test.compute')
        self.assertEqual(entry['rate_limit_per_minute'], 7)
        self.assertEqual(len(entry['fields']), 2)
        partner_fe = [f for f in entry['fields']
                      if f['model_field'] == 'partner_id'][0]
        self.assertEqual(partner_fe['data_endpoint'], 'exp_partner')

    def test_roundtrip_create_in_clean_target(self):
        export = self._export(self.partner_ep | self.main_ep)
        # simulate a clean target: drop both endpoints
        self.main_ep.unlink()
        self.partner_ep.unlink()
        Endpoint = self.env['kw.api.custom.endpoint']
        result = Endpoint._kw_import_endpoints(export, mode='upsert')
        self.assertEqual(result['created'], 2)
        new_main = Endpoint.search([('api_name', '=', 'exp_main')])
        self.assertEqual(len(new_main), 1)
        self.assertEqual(new_main.model_id, self.compute_model)
        self.assertEqual(new_main.rate_limit_per_minute, 7)
        # the data_endpoint link is restored by api_name
        partner_fe = new_main.field_ids.filtered(
            lambda f: f.name == 'partner_id')
        self.assertEqual(partner_fe.data_endpoint_id.api_name, 'exp_partner')

    def test_upsert_updates_existing(self):
        export = self._export(self.main_ep)
        export[0]['rate_limit_per_minute'] = 99
        result = self.env['kw.api.custom.endpoint']._kw_import_endpoints(
            export, mode='upsert')
        self.assertEqual(result['updated'], 1)
        self.assertEqual(result['created'], 0)
        self.assertEqual(self.main_ep.rate_limit_per_minute, 99)

    def test_import_skips_unknown_model(self):
        result = self.env['kw.api.custom.endpoint']._kw_import_endpoints(
            [{'api_name': 'bad', 'model': 'no.such.model'}], mode='upsert')
        self.assertEqual(result['created'], 0)
        self.assertEqual(len(result['skipped']), 1)

    def test_export_omits_random_log_source_name(self):
        entry = self._export(self.main_ep)[0]
        self.assertNotIn('id', entry)
        # the log source's random name must not be part of the payload
        self.assertNotIn(
            self.main_ep.kw_http_request_log_source_id.name,
            json.dumps(entry))

    def test_export_omits_restricted_fields_for_non_system_user(self):
        self.main_ep.sudo().write({
            'code_snippet': "result = {'payload': {}}"})
        partner_fe = self.main_ep.field_ids.filtered(
            lambda f: f.name == 'partner_id')
        partner_fe.sudo().write({
            'kind': 'eval', 'eval_source': 'record.name'})
        entry = self._export(
            self.main_ep.with_user(self._api_admin()))[0]
        self.assertNotIn('code_snippet', entry)
        field_entry = [f for f in entry['fields']
                       if f['model_field'] == 'partner_id'][0]
        self.assertNotIn('eval_source', field_entry)

    def test_api_admin_import_skips_locked_endpoints(self):
        """main_ep is privileged, partner_ep is its data endpoint: both
        are left as they are, the rest of the file is imported."""
        self.main_ep.respect_acl = False
        export = self._export(self.partner_ep | self.main_ep)
        for entry in export:
            entry['name'] = 'Changed'
        # a link the second pass of the import would write
        export[1]['fields'][1]['data_endpoint'] = 'exp_new'
        export.append({
            'name': 'New EP', 'api_name': 'exp_new', 'model': 'res.partner',
            'fields': [{'model_field': 'name'},
                       {'model_field': 'parent_id',
                        'data_endpoint': 'exp_partner'}]})
        lines = (self.partner_ep | self.main_ep).field_ids
        result = self._import_as_api_admin(export)
        self.assertEqual((result['created'], result['updated']), (1, 0))
        self.assertEqual(len(result['skipped']), 2)
        for api_name, reason in zip(
                ('exp_partner', 'exp_main'), result['skipped']):
            self.assertIn(api_name, reason)
            self.assertIn('System administrator', reason)
        self.assertEqual(self.partner_ep.name, 'Partner EP')
        self.assertEqual(self.main_ep.name, 'Main EP')
        self.assertEqual(
            (self.partner_ep | self.main_ep).field_ids, lines)
        self.assertEqual(
            self.main_ep.field_ids.data_endpoint_id, self.partner_ep)
        new = self.env['kw.api.custom.endpoint'].search(
            [('api_name', '=', 'exp_new')])
        self.assertEqual(new.field_ids.data_endpoint_id, self.partner_ep)

    @staticmethod
    def _entry(api_name, **extra):
        """An import entry without the log settings."""
        return dict({
            'api_name': api_name, 'name': 'Changed',
            'model': 'kw.api.test.compute',
            'fields': [{'model_field': 'name'}]}, **extra)

    def test_api_admin_import_ignores_restricted_values(self):
        """code_snippet and run_as_login in the file neither fail the
        import nor change what is stored."""
        snippet = "result = {'payload': {}}"
        self.main_ep.code_snippet = snippet
        restricted = {
            'code_snippet': 'result = {}', 'run_as_login': 'admin'}
        result = self._import_as_api_admin([
            self._entry('exp_main', **restricted),
            self._entry('exp_copy', **restricted)])
        self.assertEqual(
            result, {'created': 1, 'updated': 1, 'skipped': []})
        self.assertEqual(self.main_ep.name, 'Changed')
        self.assertEqual(self.main_ep.code_snippet, snippet)
        self.assertFalse(self.main_ep.run_as_user_id)
        copy = self.env['kw.api.custom.endpoint'].search(
            [('api_name', '=', 'exp_copy')])
        self.assertFalse(copy.code_snippet)
        self.assertFalse(copy.run_as_user_id)

    def test_api_admin_import_accepts_empty_run_as_login(self):
        result = self._import_as_api_admin(
            [self._entry('exp_main', run_as_login=False)])
        self.assertEqual(result['updated'], 1)

    def test_api_admin_import_keeps_snippet_when_file_has_none(self):
        """An empty code_snippet in the file does not wipe the stored
        one."""
        snippet = "result = {'payload': {}}"
        self.main_ep.code_snippet = snippet
        result = self._import_as_api_admin(
            [self._entry('exp_main', code_snippet=False)])
        self.assertEqual(result['updated'], 1)
        self.assertEqual(self.main_ep.code_snippet, snippet)

    def test_api_admin_updates_from_system_admin_export(self):
        """An unmodified export file is accepted from an API admin."""
        export = self._export(self.main_ep)
        result = self._import_as_api_admin(export)
        self.assertEqual(result['updated'], 1)

    def test_api_admin_creates_from_system_admin_export(self):
        export = self._export(self.main_ep)
        export[0]['api_name'] = 'exp_copy'
        result = self._import_as_api_admin(export)
        self.assertEqual(result['created'], 1)

    # --- log settings and "active", which only a System admin may import ---

    def _log_settings(self):
        """Values that differ from the defaults and from main_ep."""
        return {
            'is_log_enabled': False, 'log_retention_period': 11,
            'body_text_log_limit': 12, 'type': 'xml',
            'alert_on_error': True, 'alert_min_code': 400,
            'rate_limit_per_minute': 13}

    def test_api_admin_import_keeps_log_settings(self):
        stored = {
            'is_log_enabled': True, 'log_retention_period': 21,
            'body_text_log_limit': 22, 'type': 'html',
            'alert_on_error': False, 'alert_min_code': 500,
            'rate_limit_per_minute': 23}
        alert_user = self.env.ref('base.user_admin')
        self.main_ep.write(dict(stored, alert_user_ids=alert_user.ids))
        settings = dict(self._log_settings(), active=False, alert_logins=[])
        with self.assertLogs(ENDPOINT_LOGGER, level='WARNING') as logs:
            result = self._import_as_api_admin(
                [self._entry('exp_main', **settings)])
        self.assertEqual(result['updated'], 1)
        self.assertEqual(self.main_ep.name, 'Changed')
        self.assertTrue(self.main_ep.active)
        self.assertEqual(self.main_ep.alert_user_ids, alert_user)
        for name, value in stored.items():
            self.assertEqual(self.main_ep[name], value, name)
        # one message for the entry, with every ignored key
        self.assertEqual(len(logs.output), 1)
        for name in settings:
            self.assertIn(name, logs.output[0])

    def test_api_admin_import_creates_with_default_log_settings(self):
        result = self._import_as_api_admin([self._entry(
            'exp_copy', active=True, alert_logins=['admin'],
            **self._log_settings())])
        self.assertEqual(result['created'], 1)
        Endpoint = self.env['kw.api.custom.endpoint']
        created = Endpoint.search([('api_name', '=', 'exp_copy')])
        standard = Endpoint.create({
            'name': 'Standard', 'api_name': 'exp_standard',
            'model_id': self.compute_model.id})
        self.assertFalse(created.alert_user_ids)
        for name in self._log_settings():
            self.assertEqual(created[name], standard[name], name)

    def test_api_admin_import_skips_new_inactive_endpoint(self):
        result = self._import_as_api_admin([
            self._entry('exp_inactive', active=False),
            self._entry('exp_copy')])
        self.assertEqual((result['created'], result['updated']), (1, 0))
        self.assertEqual(len(result['skipped']), 1)
        self.assertIn('exp_inactive', result['skipped'][0])
        self.assertIn('inactive', result['skipped'][0])
        self.assertFalse(self._find_any('exp_inactive'))
        self.assertTrue(self._find_any('exp_copy').active)

    def test_system_admin_import_writes_log_settings(self):
        settings = self._log_settings()
        result = self.env['kw.api.custom.endpoint']._kw_import_endpoints([
            self._entry('exp_main', active=False, alert_logins=['admin'],
                        **settings),
            self._entry('exp_inactive', active=False)])
        self.assertEqual(
            result, {'created': 1, 'updated': 1, 'skipped': []})
        self.assertFalse(self.main_ep.active)
        self.assertEqual(
            self.main_ep.alert_user_ids, self.env.ref('base.user_admin'))
        for name, value in settings.items():
            self.assertEqual(self.main_ep[name], value, name)
        self.assertFalse(self._find_any('exp_inactive').active)

    # --- archived endpoints ---

    def _find_any(self, api_name):
        return self.env['kw.api.custom.endpoint'].with_context(
            active_test=False).search([('api_name', '=', api_name)])

    def test_system_admin_import_updates_archived_endpoint(self):
        for extra, active in (
                ({}, False), ({'active': False}, False),
                ({'active': True}, True)):
            with self.subTest(extra=extra):
                self.main_ep.write({'active': False, 'name': 'Archived'})
                result = self.env[
                    'kw.api.custom.endpoint']._kw_import_endpoints(
                        [self._entry('exp_main', **extra)])
                self.assertEqual(
                    result, {'created': 0, 'updated': 1, 'skipped': []})
                self.assertEqual(self.main_ep.name, 'Changed')
                self.assertEqual(self.main_ep.active, active)
                self.assertEqual(self._find_any('exp_main'), self.main_ep)

    def test_api_admin_import_leaves_endpoint_archived(self):
        self.main_ep.active = False
        result = self._import_as_api_admin(
            [self._entry('exp_main', active=True)])
        self.assertEqual(
            result, {'created': 0, 'updated': 1, 'skipped': []})
        self.assertEqual(self.main_ep.name, 'Changed')
        self.assertFalse(self.main_ep.active)

    def test_api_admin_import_skips_archived_locked_endpoint(self):
        self.main_ep.write({'active': False, 'respect_acl': False})
        result = self._import_as_api_admin(
            [self._entry('exp_main'), self._entry('exp_copy')])
        self.assertEqual((result['created'], result['updated']), (1, 0))
        self.assertEqual(len(result['skipped']), 1)
        self.assertIn('exp_main', result['skipped'][0])
        self.assertEqual(self.main_ep.name, 'Main EP')
        self.assertFalse(self.main_ep.active)

    @mute_logger('odoo.sql_db')
    def test_create_mode_refuses_name_of_archived_endpoint(self):
        self.main_ep.active = False
        self.env.flush_all()
        with self.assertRaises(IntegrityError):
            self.env['kw.api.custom.endpoint']._kw_import_endpoints(
                [self._entry('exp_main')], mode='create')

    # --- eval expressions, which an update by an API admin would erase ---

    def _set_expression(self, **vals):
        line = self.main_ep.field_ids[0]
        line.write(dict(vals, eval_source='record.name'))
        return line

    def _assert_expression_kept(self, line):
        """An API admin imports his own export of main_ep and one more
        endpoint: only the latter is imported."""
        lines = self.main_ep.field_ids
        api_admin = self._api_admin()
        entry = self.main_ep.with_user(api_admin)._kw_export_dict()
        entry['name'] = 'Changed'
        result = self.env['kw.api.custom.endpoint'].with_user(
            api_admin)._kw_import_endpoints(
                [entry, self._entry('exp_copy')])
        self.assertEqual((result['created'], result['updated']), (1, 0))
        self.assertEqual(len(result['skipped']), 1)
        self.assertIn('exp_main', result['skipped'][0])
        self.assertIn('eval expressions', result['skipped'][0])
        self.assertNotIn('record.name', result['skipped'][0])
        self.assertEqual(self.main_ep.name, 'Main EP')
        self.assertEqual(self.main_ep.field_ids, lines)
        self.assertEqual(line.eval_source, 'record.name')
        self.assertTrue(self._find_any('exp_copy'))

    def test_api_admin_import_keeps_eval_expression(self):
        self._assert_expression_kept(self._set_expression(kind='eval'))

    def test_api_admin_import_keeps_expression_of_plain_field(self):
        """The expression is kept whatever the kind of the field is."""
        self._assert_expression_kept(self._set_expression(kind='field'))

    def test_api_admin_import_keeps_expression_of_archived_endpoint(self):
        line = self._set_expression(kind='eval')
        self.main_ep.active = False
        self._assert_expression_kept(line)
        self.assertFalse(self.main_ep.active)

    def test_eval_expression_imported_only_by_system_admin(self):
        """An endpoint without expressions is updated by both users, the
        expression from the file is written only for a System admin."""
        entry = self._entry('exp_main', fields=[{
            'model_field': 'name', 'kind': 'eval',
            'eval_source': 'record.name'}])
        result = self._import_as_api_admin([entry])
        self.assertEqual(result['updated'], 1)
        self.assertFalse(self.main_ep.field_ids.eval_source)
        # the second import updates an endpoint that has an expression
        for expression in ('record.name', 'record.id'):
            entry['fields'][0]['eval_source'] = expression
            result = self.env[
                'kw.api.custom.endpoint']._kw_import_endpoints([entry])
            self.assertEqual(result['updated'], 1)
            self.assertEqual(
                self.main_ep.field_ids.eval_source, expression)
