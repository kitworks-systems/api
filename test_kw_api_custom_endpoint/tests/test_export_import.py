import base64
import json

from odoo.tests.common import TransactionCase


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
        admin_only_user = self.env['res.users'].sudo().create({
            'name': 'exp_admin_only', 'login': 'exp_admin_only',
            'group_ids': [(6, 0, [
                self.env.ref('kw_api.group_kw_api_admin').id])],
        })
        entry = self._export(
            self.main_ep.with_user(admin_only_user))[0]
        self.assertNotIn('code_snippet', entry)
        field_entry = [f for f in entry['fields']
                       if f['model_field'] == 'partner_id'][0]
        self.assertNotIn('eval_source', field_entry)
