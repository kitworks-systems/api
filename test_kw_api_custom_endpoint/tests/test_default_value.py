import json

from odoo.tests.common import HttpCase, tagged


@tagged('-at_install', 'post_install')
class TestDefaultValue(HttpCase):
    """``kw.api.custom.endpoint.field.get_default_value()`` and the
    ``is_set_default_value`` substitution it feeds
    (``_kw_prepare_inbound_data()``: "if field.is_set_default_value and
    field.name not in data: data[field.name] = field.get_default_value()").
    """

    def setUp(self):
        super().setUp()
        self.env['ir.config_parameter'].sudo().set_param(
            'web.base.url', self.base_url())
        self.Parent = self.env['kw.api.test.parent'].sudo()
        self.Category = self.env['kw.api.test.category'].sudo()
        self.Tag = self.env['kw.api.test.tag'].sudo()
        self.Line = self.env['kw.api.test.line'].sudo()
        self.Endpoint = self.env['kw.api.custom.endpoint'].sudo()
        self.EndpointField = self.env[
            'kw.api.custom.endpoint.field'].sudo()
        self.DefaultM2M = self.env[
            'kw.api.custom.endpoint.field.default.m2m'].sudo()

    def _field(self, model, name):
        return self.env['ir.model.fields'].sudo().search(
            [('model', '=', model), ('name', '=', name)], limit=1)

    def _model(self, model):
        return self.env['ir.model'].sudo().search(
            [('model', '=', model)], limit=1)

    def _make_endpoint(self, api_name, model, fields_spec, **extra):
        field_ids = []
        for spec in fields_spec:
            spec = dict(spec)
            fname = spec.pop('field')
            spec['model_field_id'] = self._field(model, fname).id
            field_ids.append((0, 0, spec))
        vals = {
            'name': api_name, 'api_name': api_name,
            'model_id': self._model(model).id,
            'kind': 'fields', 'respect_acl': False,
            'is_token_required': False,  # nosec B105
            'is_api_key_required': False, 'is_log_enabled': False,
            'is_create_enabled': True, 'is_update_enabled': True,
            'is_paginated': False, 'field_ids': field_ids}
        vals.update(extra)
        return self.Endpoint.create(vals)

    def _post(self, path, payload):
        return self.url_open(
            '/kw_api/custom/%s' % path, data=json.dumps(payload),
            headers={'Content-Type': 'application/json'})

    def _make_field(self, model, name, **extra):
        endpoint = self._make_endpoint(
            'dv_%s' % name, model, [{'field': name}])
        field = endpoint.field_ids[0]
        if extra:
            field.write(extra)
        return field

    # -- get_default_value(): selection ----------------------------------

    def test_get_default_value_selection_returns_string_not_recordset(self):
        state_field = self._field('kw.api.test.parent', 'state')
        selection = self.env['ir.model.fields.selection'].sudo().search([
            ('field_id', '=', state_field.id), ('value', '=', 'done')],
            limit=1)
        self.assertTrue(selection, 'selection option "done" must exist')
        field = self._make_field(
            'kw.api.test.parent', 'state',
            is_set_default_value=True,
            default_value_selection_id=selection.id)
        value = field.get_default_value()
        self.assertIsInstance(value, str)
        self.assertEqual(value, 'done')

    def test_get_default_value_selection_unset_returns_false(self):
        field = self._make_field(
            'kw.api.test.parent', 'state', is_set_default_value=True)
        self.assertFalse(field.get_default_value())

    # -- get_default_value(): many2one -----------------------------------

    def test_get_default_value_many2one_returns_id(self):
        category = self.Category.create({'name': 'Cat', 'code': 'C1'})
        field = self._make_field(
            'kw.api.test.parent', 'category_id',
            is_set_default_value=True,
            default_value_many2one_id=category.id)
        value = field.get_default_value()
        self.assertEqual(value, category.id)
        self.assertIsInstance(value, int)

    # -- get_default_value(): many2many / one2many serializability ------

    def test_get_default_value_many2many_returns_replace_command(self):
        t1 = self.Tag.create({'name': 'T1'})
        t2 = self.Tag.create({'name': 'T2'})
        field = self._make_field(
            'kw.api.test.parent', 'tag_ids', is_set_default_value=True)
        for tag in (t1, t2):
            self.DefaultM2M.create({
                'field_id': field.id,
                'value_ref': '%s,%d' % (tag._name, tag.id)})
        value = field.get_default_value()
        self.assertEqual(len(value), 1)
        command = value[0]
        self.assertEqual(command[0], 6)
        self.assertEqual(set(command[2]), {t1.id, t2.id})

    def test_get_default_value_one2many_returns_link_commands(self):
        line = self.Line.create({'name': 'L1', 'parent_id': (
            self.Parent.create({'name': 'Owner'})).id})
        field = self._make_field(
            'kw.api.test.parent', 'line_ids', is_set_default_value=True)
        self.DefaultM2M.create({
            'field_id': field.id,
            'value_ref': '%s,%d' % (line._name, line.id)})
        value = field.get_default_value()
        self.assertEqual(value, [(4, line.id)])

    # -- is_set_default_value substitution via change() -------------------

    def test_default_value_char_applied_when_param_missing(self):
        self._make_endpoint('dv_char_apply', 'kw.api.test.parent', [
            {'field': 'name'},
            {'field': 'ref', 'is_set_default_value': True,
             'default_value_char': 'auto-ref'}])
        resp = self._post('dv_char_apply', {'name': 'P1'})
        self.assertEqual(resp.status_code, 200, resp.text)
        parent = self.Parent.browse(resp.json()['content']['id'])
        self.assertEqual(parent.ref, 'auto-ref')

    def test_default_value_char_not_applied_when_param_present(self):
        self._make_endpoint('dv_char_keep', 'kw.api.test.parent', [
            {'field': 'name'},
            {'field': 'ref', 'is_set_default_value': True,
             'default_value_char': 'auto-ref'}])
        resp = self._post(
            'dv_char_keep', {'name': 'P2', 'ref': 'explicit'})
        self.assertEqual(resp.status_code, 200, resp.text)
        parent = self.Parent.browse(resp.json()['content']['id'])
        self.assertEqual(parent.ref, 'explicit')

    def test_default_value_many2one_applied_when_missing(self):
        category = self.Category.create({'name': 'DefCat', 'code': 'DC'})
        self._make_endpoint('dv_m2o_apply', 'kw.api.test.parent', [
            {'field': 'name'},
            {'field': 'category_id', 'is_set_default_value': True,
             'default_value_many2one_id': category.id}])
        resp = self._post('dv_m2o_apply', {'name': 'P3'})
        self.assertEqual(resp.status_code, 200, resp.text)
        parent = self.Parent.browse(resp.json()['content']['id'])
        self.assertEqual(parent.category_id, category)

    def test_default_value_many2many_applied_when_missing(self):
        t1 = self.Tag.create({'name': 'DT1'})
        t2 = self.Tag.create({'name': 'DT2'})
        endpoint = self._make_endpoint('dv_m2m_apply', 'kw.api.test.parent', [
            {'field': 'name'},
            {'field': 'tag_ids', 'is_set_default_value': True}])
        field = endpoint.field_ids.filtered(lambda f: f.name == 'tag_ids')
        for tag in (t1, t2):
            self.DefaultM2M.create({
                'field_id': field.id,
                'value_ref': '%s,%d' % (tag._name, tag.id)})
        resp = self._post('dv_m2m_apply', {'name': 'P4'})
        self.assertEqual(resp.status_code, 200, resp.text)
        parent = self.Parent.browse(resp.json()['content']['id'])
        self.assertEqual(set(parent.tag_ids.ids), {t1.id, t2.id})
