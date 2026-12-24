from odoo import Command
from odoo.tests.common import TransactionCase


class TestSearchWhitelist(TransactionCase):
    """Query filters reach the domain only through the endpoint's search
    whitelist: a searchable field, or a searchable field of the data
    endpoint configured on a relational field. Any other key, a dotted
    path among them, is dropped, so a filter cannot be used to probe
    fields the admin did not expose.

    Fixture: an endpoint on res.partner with searchable name, parent_id
    (with a data endpoint whose only searchable field is name) and
    user_id (no data endpoint).
    """
    def setUp(self):
        super().setUp()
        model = self.env['ir.model'].sudo().search(
            [('model', '=', 'res.partner')], limit=1)
        fields_by_name = {
            f.name: f for f in self.env['ir.model.fields'].sudo().search([
                ('model', '=', 'res.partner'),
                ('name', 'in', ['name', 'ref', 'parent_id', 'user_id'])])}
        Endpoint = self.env['kw.api.custom.endpoint'].sudo()
        sub_endpoint = Endpoint.create({
            'name': 'Search whitelist parent',
            'api_name': 'test_search_whitelist_parent',
            'model_id': model.id,
            'field_ids': [
                Command.create({
                    'model_field_id': fields_by_name['name'].id,
                    'is_searchable': True, }),
                Command.create({
                    'model_field_id': fields_by_name['ref'].id,
                    'is_searchable': False, }),
            ],
        })
        self.endpoint = Endpoint.create({
            'name': 'Search whitelist',
            'api_name': 'test_search_whitelist',
            'model_id': model.id,
            'field_ids': [
                Command.create({
                    'model_field_id': fields_by_name['name'].id,
                    'is_searchable': True, }),
                Command.create({
                    'model_field_id': fields_by_name['parent_id'].id,
                    'is_searchable': True,
                    'data_endpoint_id': sub_endpoint.id, }),
                Command.create({
                    'model_field_id': fields_by_name['user_id'].id,
                    'is_searchable': True, }),
            ],
        })

    def _domain(self, **kw):
        return self.endpoint.get_requested_domain(None, **kw)

    def test_searchable_field_filters(self):
        self.assertEqual(
            self._domain(name__like='Acme'), [('name', 'like', 'Acme')])

    def test_searchable_subfield_filters(self):
        self.assertEqual(
            self._domain(parent_id__name='Acme'),
            [('parent_id.name', 'ilike', 'Acme')])

    def test_relation_by_id_filters(self):
        self.assertEqual(self._domain(user_id='7'), [('user_id', '=', 7)])

    def test_not_searchable_subfield_dropped(self):
        self.assertEqual(self._domain(parent_id__ref__like='A%'), [])

    def test_subfield_without_data_endpoint_dropped(self):
        self.assertEqual(self._domain(user_id__login__like='a%'), [])

    def test_dotted_path_dropped(self):
        guess = 'access_token_a%'
        self.assertEqual(
            self._domain(**{
                'user_id__kw_api_token_ids.name__like': guess,
                'parent_id.name__like': 'A%'}),
            [])
