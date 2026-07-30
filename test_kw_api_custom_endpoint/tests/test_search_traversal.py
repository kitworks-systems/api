from odoo.tests.common import HttpCase, tagged


@tagged('-at_install', 'post_install')
class TestSearchTraversal(HttpCase):

    def setUp(self):
        super().setUp()
        self.partner_a = self.env['res.partner'].sudo().create(
            {'name': 'Alpha'})
        self.partner_b = self.env['res.partner'].sudo().create(
            {'name': 'Beta'})
        Compute = self.env['kw.api.test.compute'].sudo()
        self.rec_a = Compute.create(
            {'name': 'c1', 'base_value': 1, 'partner_id': self.partner_a.id})
        self.rec_b = Compute.create(
            {'name': 'c2', 'base_value': 2, 'partner_id': self.partner_b.id})
        self.compute_model = self.env['ir.model'].sudo().search(
            [('model', '=', 'kw.api.test.compute')], limit=1)
        self.partner_model = self.env['ir.model'].sudo().search(
            [('model', '=', 'res.partner')], limit=1)

        partner_name_field = self.env['ir.model.fields'].sudo().search(
            [('model', '=', 'res.partner'), ('name', '=', 'name')], limit=1)
        self.partner_endpoint = self.env[
            'kw.api.custom.endpoint'].sudo().create({
                'name': 'Partner data endpoint',
                'api_name': 'test_trav_partner',
                'model_id': self.partner_model.id,
                'is_log_enabled': False,
                'field_ids': [(0, 0, {
                    'model_field_id': partner_name_field.id,
                    'is_searchable': True})],
            })

        name_field = self.env['ir.model.fields'].sudo().search(
            [('model', '=', 'kw.api.test.compute'),
             ('name', '=', 'name')], limit=1)
        self.partner_field = self.env['ir.model.fields'].sudo().search(
            [('model', '=', 'kw.api.test.compute'),
             ('name', '=', 'partner_id')], limit=1)
        self.endpoint = self.env['kw.api.custom.endpoint'].sudo().create({
            'name': 'Search endpoint',
            'api_name': 'test_trav',
            'is_paginated': True,
            'is_api_key_required': False,
            'is_token_required': False,  # nosec B105
            'is_log_enabled': False,
            'is_list_enabled': True,
            'respect_acl': False,
            'model_id': self.compute_model.id,
            'field_ids': [
                (0, 0, {'model_field_id': name_field.id,
                        'is_searchable': True}),
                (0, 0, {'model_field_id': self.partner_field.id,
                        'is_searchable': True,
                        'data_endpoint_id': self.partner_endpoint.id})],
        })

    def _total(self, query):
        resp = self.url_open('/kw_api/custom/test_trav?' + query)
        self.assertEqual(resp.status_code, 200)
        return resp.json()['totalElements']

    def test_flat_field_search(self):
        self.assertEqual(self._total('name__eq=c1'), 1)

    def test_m2o_id_search_always_allowed(self):
        self.assertEqual(
            self._total('partner_id__eq=%s' % self.partner_a.id), 1)

    def test_traversal_allowed_when_endpoint_configured(self):
        self.assertEqual(self._total('partner_id__name__ilike=Alpha'), 1)
        self.assertEqual(self._total('partner_id__name__ilike=Beta'), 1)

    def test_traversal_blocked_without_data_endpoint(self):
        # remove the data endpoint -> related-field search must be ignored
        self.endpoint.field_ids.filtered(
            lambda f: f.name == 'partner_id').data_endpoint_id = False
        # the filter is dropped, so both records come back
        self.assertEqual(self._total('partner_id__name__ilike=Alpha'), 2)
        # id search still works
        self.assertEqual(
            self._total('partner_id__eq=%s' % self.partner_a.id), 1)

    def test_traversal_blocked_for_unlisted_subfield(self):
        # 'phone' is not searchable on the partner endpoint -> ignored
        self.assertEqual(self._total('partner_id__phone__ilike=123'), 2)
