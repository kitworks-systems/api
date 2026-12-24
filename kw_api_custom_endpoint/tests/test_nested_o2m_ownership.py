import json

from odoo import Command
from odoo.tests.common import HttpCase, tagged


@tagged('-at_install', 'post_install')
class TestNestedO2mOwnership(HttpCase):
    """Ids of nested one2many lines (a line inside a line) are checked
    against the parent line given by id: its own lines can be updated,
    deleted and unlinked, any other id answers 422. A parent line that is
    new or found by the match field accepts no nested ids.

    Fixture: a company with two contacts, `line` and `other_line`, each
    with contacts of its own (`nested`, `sibling`, `other_nested`). Three
    chained endpoints on res.partner: company, its lines, nested lines.
    """
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls._make_partner('Nested company', is_company=True)
        cls.line = cls._make_partner('Nested line', cls.company)
        cls.other_line = cls._make_partner('Nested other line', cls.company)
        cls.nested = cls._make_partner('Nested own', cls.line)
        cls.sibling = cls._make_partner('Nested sibling', cls.line)
        cls.other_nested = cls._make_partner(
            'Nested foreign', cls.other_line)
        cls.fields_by_name = {
            f.name: f for f in cls.env['ir.model.fields'].sudo().search([
                ('model', '=', 'res.partner'),
                ('name', 'in', ['name', 'child_ids'])])}
        nested_endpoint = cls._make_endpoint('test_nested_o2m_leaf')
        cls.line_endpoint = cls._make_endpoint(
            'test_nested_o2m_line', nested_endpoint)
        cls.endpoint = cls._make_endpoint(
            'test_nested_o2m', cls.line_endpoint)

    @classmethod
    def _make_partner(cls, name, parent=None, **vals):
        return cls.env['res.partner'].sudo().create(dict(
            vals, name=name, parent_id=parent.id if parent else False))

    @classmethod
    def _make_endpoint(cls, api_name, data_endpoint=None):
        lines = [{'model_field_id': cls.fields_by_name['name'].id}]
        if data_endpoint:
            lines.append({
                'model_field_id': cls.fields_by_name['child_ids'].id,
                'data_endpoint_id': data_endpoint.id})
        return cls.env['kw.api.custom.endpoint'].sudo().create({
            'name': api_name, 'api_name': api_name,
            'model_id': cls.env['ir.model']._get_id('res.partner'),
            'is_update_enabled': True,
            'is_api_key_required': False,
            'is_token_required': False,  # nosec B105
            'is_log_enabled': False,
            'respect_acl': False,
            'field_ids': [Command.create(vals) for vals in lines],
        })

    def _set_mode(self, endpoint, **vals):
        endpoint.field_ids.filtered(
            lambda f: f.name == 'child_ids').write(vals)

    def _write_lines(self, lines):
        resp = self.url_open(
            '/kw_api/custom/test_nested_o2m/%s' % self.company.id,
            data=json.dumps({'child_ids': lines}),
            headers={'Content-Type': 'application/json'})
        self.env.invalidate_all()
        return resp

    def _write_nested(self, nested_lines):
        return self._write_lines(
            [{'id': self.line.id, 'child_ids': nested_lines}])

    def _assert_nested_refused(self, partner, parent_line):
        """No command with the id of partner passes in parent_line."""
        name, parent = partner.name, partner.parent_id
        for command in ({'_delete': True}, {'_unlink': True},
                        {'name': 'Changed'}):
            with self.subTest(command=command):
                resp = self._write_lines([dict(
                    parent_line,
                    child_ids=[dict(command, id=partner.id)])])
                self.assertEqual(resp.status_code, 422, resp.text)
                self.assertEqual(
                    resp.json()['error']['code'], 'validation_error')
                self.assertTrue(partner.exists())
                self.assertEqual(partner.parent_id, parent)
                self.assertEqual(partner.name, name)

    def test_delete_own_nested_line(self):
        resp = self._write_nested([{'id': self.nested.id, '_delete': True}])
        self.assertEqual(resp.status_code, 200, resp.text)
        self.assertFalse(self.nested.exists())
        self.assertEqual(self.line.child_ids, self.sibling)

    def test_unlink_own_nested_line(self):
        resp = self._write_nested([{'id': self.nested.id, '_unlink': True}])
        self.assertEqual(resp.status_code, 200, resp.text)
        self.assertTrue(self.nested.exists())
        self.assertFalse(self.nested.parent_id)

    def test_update_own_nested_line(self):
        resp = self._write_nested([{'id': self.nested.id, 'name': 'New'}])
        self.assertEqual(resp.status_code, 200, resp.text)
        self.assertEqual(self.nested.name, 'New')
        self.assertEqual(self.nested.parent_id, self.line)

    def test_nested_line_of_other_line_refused(self):
        self._assert_nested_refused(self.other_nested, {'id': self.line.id})

    def test_nested_ids_refused_in_new_line(self):
        self._assert_nested_refused(self.nested, {'name': 'New line'})

    def test_nested_ids_refused_in_line_found_by_match_field(self):
        self._set_mode(
            self.endpoint, inbound_relation_mode='find_update_or_create',
            match_field='name')
        found = self._write_lines([{'name': self.line.name}])
        self.assertEqual(found.status_code, 200, found.text)
        self.assertEqual(
            self.company.child_ids, self.line | self.other_line)
        self._assert_nested_refused(self.nested, {'name': self.line.name})

    def test_nested_sync_keeps_absent_lines(self):
        self._set_mode(self.line_endpoint, inbound_relation_mode='sync')
        resp = self._write_nested([{'id': self.nested.id, 'name': 'New'}])
        self.assertEqual(resp.status_code, 200, resp.text)
        self.assertEqual(self.nested.name, 'New')
        self.assertEqual(self.sibling.parent_id, self.line)
