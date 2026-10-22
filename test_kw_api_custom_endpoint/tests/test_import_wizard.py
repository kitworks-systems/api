import base64
import json

from odoo.exceptions import UserError
from odoo.tests.common import TransactionCase


class TestImportWizard(TransactionCase):

    def setUp(self):
        super().setUp()
        self.partner_model = self.env['ir.model'].sudo().search(
            [('model', '=', 'res.partner')], limit=1)
        self.non_system_user = self.env['res.users'].sudo().create({
            'name': 'wiz_admin_only', 'login': 'wiz_admin_only',
            'group_ids': [(6, 0, [
                self.env.ref('kw_api.group_kw_api_admin').id])],
        })

    def _wizard(self, payload, mode='upsert', user=None):
        content = base64.b64encode(
            json.dumps(payload).encode('utf-8')).decode()
        Wizard = self.env['kw.api.custom.endpoint.import.wizard']
        if user:
            Wizard = Wizard.with_user(user)
        return Wizard.create(
            {'file': content, 'filename': 'export.json', 'mode': mode})

    def test_invalid_json_raises_user_error(self):
        wizard = self.env['kw.api.custom.endpoint.import.wizard'].create({
            'file': base64.b64encode(b'not-json-at-all{{').decode(),
            'filename': 'bad.json',
        })
        with self.assertRaises(UserError):
            wizard.action_import()

    def test_non_list_non_dict_json_raises_user_error(self):
        wizard = self._wizard(42)
        with self.assertRaises(UserError):
            wizard.action_import()

    def test_dict_entry_is_wrapped_as_list_and_imported(self):
        wizard = self._wizard({
            'name': 'Wiz Single', 'api_name': 'wiz_single',
            'model': 'res.partner', 'fields': []})
        wizard.action_import()
        endpoint = self.env['kw.api.custom.endpoint'].search(
            [('api_name', '=', 'wiz_single')])
        self.assertEqual(len(endpoint), 1)
        self.assertIn('Created: 1', wizard.result_summary)

    def test_mode_create_creates_new_endpoint(self):
        wizard = self._wizard(
            [{'name': 'Wiz Create Mode', 'api_name': 'wiz_create_mode',
              'model': 'res.partner', 'fields': []}], mode='create')
        wizard.action_import()
        self.assertIn('Created: 1, Updated: 0', wizard.result_summary)
        endpoint = self.env['kw.api.custom.endpoint'].search(
            [('api_name', '=', 'wiz_create_mode')])
        self.assertEqual(len(endpoint), 1)

    def test_summary_lists_skipped_entries(self):
        wizard = self._wizard(
            [{'api_name': 'wiz_bad', 'model': 'no.such.model'}])
        wizard.action_import()
        self.assertIn('Skipped:', wizard.result_summary)
        self.assertIn('wiz_bad', wizard.result_summary)

    def test_action_import_returns_form_action(self):
        wizard = self._wizard(
            [{'name': 'Wiz Action', 'api_name': 'wiz_action',
              'model': 'res.partner', 'fields': []}])
        action = wizard.action_import()
        self.assertEqual(action['res_model'], wizard._name)
        self.assertEqual(action['res_id'], wizard.id)
        self.assertEqual(action['view_mode'], 'form')

    def test_restricted_key_present_is_wiped_for_non_system_importer(self):
        wizard = self._wizard(
            [{'name': 'Wiz Restricted', 'api_name': 'wiz_restricted',
              'model': 'res.partner',
              'code_snippet': "result = {'payload': {}}", 'fields': []}],
            user=self.non_system_user)
        wizard.action_import()
        endpoint = self.env['kw.api.custom.endpoint'].sudo().search(
            [('api_name', '=', 'wiz_restricted')])
        self.assertFalse(endpoint.code_snippet)

    def test_absent_restricted_key_leaves_existing_value_untouched(self):
        endpoint = self.env['kw.api.custom.endpoint'].sudo().create({
            'name': 'Wiz Existing', 'api_name': 'wiz_keep',
            'model_id': self.partner_model.id,
            'code_snippet': "result = {'payload': {}}",
            'is_log_enabled': False,
        })
        wizard = self._wizard(
            [{'api_name': 'wiz_keep', 'model': 'res.partner', 'fields': []}],
            user=self.non_system_user)
        wizard.action_import()
        endpoint.invalidate_recordset()
        self.assertEqual(
            endpoint.code_snippet, "result = {'payload': {}}")
