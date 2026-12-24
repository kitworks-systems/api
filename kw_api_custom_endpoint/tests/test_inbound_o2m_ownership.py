import json

from odoo import Command
from odoo.tests.common import HttpCase, tagged


@tagged('-at_install', 'post_install')
class TestInboundO2mOwnership(HttpCase):
    """A one2many line sent in a POST body can only touch lines of the
    record being written: update, `_delete` and `_unlink` of a foreign id
    answer 422 and leave that line alone. Odoo itself applies these
    commands to any id of the comodel.

    Fixture: an endpoint on res.partner keyed by id, with create and
    update enabled, no api key, no token, legacy superuser execution and
    changeable name and child_ids (no data endpoint). Two companies, each
    with one contact.
    """
    def setUp(self):
        super().setUp()
        Partner = self.env['res.partner'].sudo()
        self.own_parent = Partner.create({
            'name': 'O2m own parent', 'is_company': True})
        self.own_child = Partner.create({
            'name': 'O2m own child', 'parent_id': self.own_parent.id})
        self.foreign_parent = Partner.create({
            'name': 'O2m foreign parent', 'is_company': True})
        self.foreign_child = Partner.create({
            'name': 'O2m foreign child',
            'parent_id': self.foreign_parent.id})

        model = self.env['ir.model'].sudo().search(
            [('model', '=', 'res.partner')], limit=1)
        fields_by_name = {
            f.name: f for f in self.env['ir.model.fields'].sudo().search([
                ('model', '=', 'res.partner'),
                ('name', 'in', ['name', 'child_ids'])])}
        self.endpoint = self.env['kw.api.custom.endpoint'].sudo().create({
            'name': 'O2m ownership',
            'api_name': 'test_o2m_ownership',
            'model_id': model.id,
            'model_id_field': 'id',
            'is_create_enabled': True,
            'is_update_enabled': True,
            'is_api_key_required': False,
            'is_token_required': False,  # nosec B105
            'is_log_enabled': False,
            'respect_acl': False,
            'field_ids': [
                Command.create({
                    'model_field_id': fields_by_name[name].id,
                    'is_changeable': True, })
                for name in ('name', 'child_ids')],
        })

    def _post(self, body, target=None):
        url = '/kw_api/custom/%s' % self.endpoint.api_name
        if target:
            url = '%s/%s' % (url, target.id)
        return self.url_open(
            url, data=json.dumps(body).encode('utf-8'),
            headers={'Content-Type': 'application/json'})

    def _write_lines(self, lines):
        return self._post({'child_ids': lines}, target=self.own_parent)

    def _assert_refused(self, response):
        self.assertEqual(response.status_code, 422, response.text)
        self.assertEqual(
            response.json()['error']['code'], 'validation_error')

    def _assert_foreign_child_untouched(self):
        self.env.invalidate_all()
        self.assertTrue(self.foreign_child.exists())
        self.assertEqual(self.foreign_child.parent_id, self.foreign_parent)

    def test_delete_foreign_line_refused(self):
        response = self._write_lines(
            [{'id': self.foreign_child.id, '_delete': True}])
        self._assert_refused(response)
        self._assert_foreign_child_untouched()

    def test_unlink_foreign_line_refused(self):
        response = self._write_lines(
            [{'id': self.foreign_child.id, '_unlink': True}])
        self._assert_refused(response)
        self._assert_foreign_child_untouched()

    def test_update_foreign_line_refused(self):
        response = self._write_lines([{'id': self.foreign_child.id}])
        self._assert_refused(response)
        self._assert_foreign_child_untouched()

    def test_delete_foreign_line_on_create_refused(self):
        """A new record has no lines yet, so any `_delete` is foreign."""
        response = self._post({
            'name': 'O2m new parent',
            'child_ids': [{'id': self.foreign_child.id, '_delete': True}]})
        self._assert_refused(response)
        self._assert_foreign_child_untouched()

    def test_delete_own_line_allowed(self):
        response = self._write_lines(
            [{'id': self.own_child.id, '_delete': True}])
        self.assertEqual(response.status_code, 200, response.text)
        self.env.invalidate_all()
        self.assertFalse(self.own_child.exists())

    def test_unlink_own_line_allowed(self):
        response = self._write_lines(
            [{'id': self.own_child.id, '_unlink': True}])
        self.assertEqual(response.status_code, 200, response.text)
        self.env.invalidate_all()
        self.assertFalse(self.own_child.parent_id)

    def test_subfield_without_data_endpoint_refused(self):
        """Without a data endpoint only the match field may be sent."""
        response = self._write_lines(
            [{'id': self.own_child.id, 'name': 'Renamed'}])
        self._assert_refused(response)
        self.env.invalidate_all()
        self.assertEqual(self.own_child.name, 'O2m own child')
