import json

from odoo.tests.common import HttpCase, tagged


@tagged('-at_install', 'post_install')
class TestRelationInbound(HttpCase):

    def setUp(self):
        super().setUp()
        self.env['ir.config_parameter'].sudo().set_param(
            'web.base.url', self.base_url())
        self.Parent = self.env['kw.api.test.parent'].sudo()
        self.Line = self.env['kw.api.test.line'].sudo()
        self.Tag = self.env['kw.api.test.tag'].sudo()
        self.Category = self.env['kw.api.test.category'].sudo()
        self.Endpoint = self.env['kw.api.custom.endpoint'].sudo()
        self._seq = 0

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

    def _post(self, api_name, payload, obj_id=None):
        url = '/kw_api/custom/%s' % api_name
        if obj_id:
            url = '%s/%s' % (url, obj_id)
        return self.url_open(
            url, data=json.dumps(payload),
            headers={'Content-Type': 'application/json'})

    def test_o2m_create_lines(self):
        self._make_endpoint('rel_o2m_create', 'kw.api.test.parent', [
            {'field': 'name'},
            {'field': 'line_ids', 'relation_display': 'data_endpoint',
             'data_endpoint_id': self._make_endpoint(
                 'rel_line_a', 'kw.api.test.line',
                 [{'field': 'name'}, {'field': 'code'}]).id}])
        resp = self._post('rel_o2m_create', {
            'name': 'P', 'line_ids': [{'name': 'L1'}, {'name': 'L2'}]})
        self.assertEqual(resp.status_code, 200)
        pid = resp.json()['content']['id']
        parent = self.Parent.browse(pid)
        self.assertEqual(set(parent.line_ids.mapped('name')), {'L1', 'L2'})

    def test_o2m_update_line(self):
        line_ep = self._make_endpoint(
            'rel_line_b', 'kw.api.test.line',
            [{'field': 'name'}, {'field': 'code'}])
        self._make_endpoint('rel_o2m_upd', 'kw.api.test.parent', [
            {'field': 'name'},
            {'field': 'line_ids', 'data_endpoint_id': line_ep.id}])
        parent = self.Parent.create(
            {'name': 'P', 'line_ids': [(0, 0, {'name': 'old'})]})
        line = parent.line_ids
        resp = self._post('rel_o2m_upd', {
            'line_ids': [{'id': line.id, 'name': 'new'}]}, obj_id=parent.id)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(line.name, 'new')

    def test_o2m_delete_marker(self):
        line_ep = self._make_endpoint(
            'rel_line_c', 'kw.api.test.line', [{'field': 'name'}])
        self._make_endpoint('rel_o2m_del', 'kw.api.test.parent', [
            {'field': 'name'},
            {'field': 'line_ids', 'data_endpoint_id': line_ep.id}])
        parent = self.Parent.create(
            {'name': 'P', 'line_ids': [(0, 0, {'name': 'doomed'})]})
        line = parent.line_ids
        resp = self._post('rel_o2m_del', {
            'line_ids': [{'id': line.id, '_delete': True}]},
            obj_id=parent.id)
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(line.exists())

    def test_o2m_sync_removes_absent(self):
        line_ep = self._make_endpoint(
            'rel_line_d', 'kw.api.test.line', [{'field': 'name'}])
        self._make_endpoint('rel_o2m_sync', 'kw.api.test.parent', [
            {'field': 'name'},
            {'field': 'line_ids', 'data_endpoint_id': line_ep.id,
             'inbound_relation_mode': 'sync'}])
        parent = self.Parent.create({'name': 'P', 'line_ids': [
            (0, 0, {'name': 'keep'}), (0, 0, {'name': 'drop'})]})
        keep = parent.line_ids.filtered(lambda x: x.name == 'keep')
        drop = parent.line_ids.filtered(lambda x: x.name == 'drop')
        resp = self._post('rel_o2m_sync', {
            'line_ids': [{'id': keep.id, 'name': 'keep'}]}, obj_id=parent.id)
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(keep.exists())
        self.assertFalse(drop.exists())

    def test_o2m_required_blocking(self):
        line_ep = self._make_endpoint(
            'rel_line_e', 'kw.api.test.line',
            [{'field': 'name'}, {'field': 'code'}])
        self._make_endpoint('rel_o2m_req', 'kw.api.test.parent', [
            {'field': 'name'}, {'field': 'ref'},
            {'field': 'line_ids', 'data_endpoint_id': line_ep.id}])
        resp = self._post('rel_o2m_req', {
            'name': 'P', 'ref': 'req_block',
            'line_ids': [{'code': 'x'}]})
        self.assertEqual(resp.status_code, 422)
        self.assertIn('name', resp.json()['error']['message'])
        self.assertFalse(self.Parent.search([('ref', '=', 'req_block')]))

    def test_m2m_replace_with_ints(self):
        self._make_endpoint('rel_m2m_repl', 'kw.api.test.parent', [
            {'field': 'name'}, {'field': 'tag_ids'}])
        t1 = self.Tag.create({'name': 'T1'})
        t2 = self.Tag.create({'name': 'T2'})
        resp = self._post('rel_m2m_repl', {
            'name': 'P', 'tag_ids': [t1.id, t2.id]})
        self.assertEqual(resp.status_code, 200)
        parent = self.Parent.browse(resp.json()['content']['id'])
        self.assertEqual(set(parent.tag_ids.ids), {t1.id, t2.id})
        resp = self._post('rel_m2m_repl', {
            'tag_ids': [t1.id]}, obj_id=parent.id)
        self.assertEqual(set(parent.tag_ids.ids), {t1.id})

    def test_m2m_empty_clears(self):
        self._make_endpoint('rel_m2m_clear', 'kw.api.test.parent', [
            {'field': 'name'}, {'field': 'tag_ids'}])
        t1 = self.Tag.create({'name': 'T1'})
        parent = self.Parent.create(
            {'name': 'P', 'tag_ids': [(6, 0, t1.ids)]})
        self.assertEqual(parent.tag_ids.ids, [t1.id])
        resp = self._post('rel_m2m_clear', {'tag_ids': []}, obj_id=parent.id)
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(parent.tag_ids)
        self.assertTrue(t1.exists())

    def test_m2m_link_dicts_no_create(self):
        self._make_endpoint('rel_m2m_link', 'kw.api.test.parent', [
            {'field': 'name'}, {'field': 'tag_ids'}])
        t1 = self.Tag.create({'name': 'T1'})
        before = self.Tag.search_count([])
        resp = self._post('rel_m2m_link', {
            'name': 'P', 'tag_ids': [{'id': t1.id}]})
        self.assertEqual(resp.status_code, 200)
        parent = self.Parent.browse(resp.json()['content']['id'])
        self.assertEqual(parent.tag_ids.ids, [t1.id])
        self.assertEqual(self.Tag.search_count([]), before)

    def test_m2m_default_blocks_create(self):
        self._make_endpoint('rel_m2m_block', 'kw.api.test.parent', [
            {'field': 'name'}, {'field': 'tag_ids'}])
        before = self.Tag.search_count([])
        resp = self._post('rel_m2m_block', {
            'name': 'P', 'tag_ids': [{'name': 'NewTag'}]})
        self.assertEqual(resp.status_code, 422)
        self.assertEqual(self.Tag.search_count([]), before)

    def test_m2m_find_or_create_by_code(self):
        tag_ep = self._make_endpoint(
            'rel_tag_foc', 'kw.api.test.tag',
            [{'field': 'name'}, {'field': 'code'}], model_id_field='code')
        self._make_endpoint('rel_m2m_foc', 'kw.api.test.parent', [
            {'field': 'name'},
            {'field': 'tag_ids', 'data_endpoint_id': tag_ep.id,
             'inbound_relation_mode': 'find_or_create'}])
        existing = self.Tag.create({'name': 'Exist', 'code': 'EX'})
        before = self.Tag.search_count([])
        resp = self._post('rel_m2m_foc', {
            'name': 'P', 'tag_ids': [
                {'code': 'EX', 'name': 'ignored'},
                {'code': 'NEW', 'name': 'Created'}]})
        self.assertEqual(resp.status_code, 200)
        parent = self.Parent.browse(resp.json()['content']['id'])
        self.assertEqual(self.Tag.search_count([]), before + 1)
        new = self.Tag.search([('code', '=', 'NEW')])
        self.assertEqual(set(parent.tag_ids.ids), {existing.id, new.id})
        self.assertEqual(new.name, 'Created')

    def test_m2m_sync_replaces(self):
        tag_ep = self._make_endpoint(
            'rel_tag_sync', 'kw.api.test.tag',
            [{'field': 'name'}, {'field': 'code'}], model_id_field='code')
        self._make_endpoint('rel_m2m_sync', 'kw.api.test.parent', [
            {'field': 'name'},
            {'field': 'tag_ids', 'data_endpoint_id': tag_ep.id,
             'inbound_relation_mode': 'sync'}])
        keep = self.Tag.create({'name': 'Keep', 'code': 'K'})
        drop = self.Tag.create({'name': 'Drop', 'code': 'D'})
        parent = self.Parent.create(
            {'name': 'P', 'tag_ids': [(6, 0, (keep + drop).ids)]})
        before = self.Tag.search_count([])
        resp = self._post('rel_m2m_sync', {
            'tag_ids': [
                {'code': 'K'},
                {'code': 'NEW', 'name': 'Created'}]}, obj_id=parent.id)
        self.assertEqual(resp.status_code, 200)
        new = self.Tag.search([('code', '=', 'NEW')])
        self.assertEqual(set(parent.tag_ids.ids), {keep.id, new.id})
        self.assertEqual(self.Tag.search_count([]), before + 1)
        self.assertTrue(drop.exists())

    def test_m2o_inline_create(self):
        cat_ep = self._make_endpoint(
            'rel_cat_a', 'kw.api.test.category',
            [{'field': 'name'}, {'field': 'code'}])
        self._make_endpoint('rel_m2o_create', 'kw.api.test.parent', [
            {'field': 'name'},
            {'field': 'category_id', 'data_endpoint_id': cat_ep.id,
             'inbound_relation_mode': 'create'}])
        resp = self._post('rel_m2o_create', {
            'name': 'P', 'category_id': {'name': 'Cat', 'code': 'C'}})
        self.assertEqual(resp.status_code, 200)
        parent = self.Parent.browse(resp.json()['content']['id'])
        self.assertTrue(parent.category_id)
        self.assertEqual(parent.category_id.name, 'Cat')

    def test_m2o_find_or_create_external_key(self):
        cat_ep = self._make_endpoint(
            'rel_cat_b', 'kw.api.test.category',
            [{'field': 'name'}, {'field': 'code'}], model_id_field='code')
        self._make_endpoint('rel_m2o_foc', 'kw.api.test.parent', [
            {'field': 'name'},
            {'field': 'category_id', 'data_endpoint_id': cat_ep.id,
             'inbound_relation_mode': 'find_or_create'}])
        existing = self.Category.create({'name': 'Cat1', 'code': 'C1'})
        before = self.Category.search_count([])
        resp = self._post('rel_m2o_foc', {'name': 'P1', 'category_id': 'C1'})
        self.assertEqual(resp.status_code, 200)
        p1 = self.Parent.browse(resp.json()['content']['id'])
        self.assertEqual(p1.category_id.id, existing.id)
        self.assertEqual(self.Category.search_count([]), before)
        resp = self._post('rel_m2o_foc', {
            'name': 'P2', 'category_id': {'code': 'C2', 'name': 'Cat2'}})
        self.assertEqual(resp.status_code, 200)
        p2 = self.Parent.browse(resp.json()['content']['id'])
        self.assertEqual(p2.category_id.code, 'C2')
        self.assertEqual(self.Category.search_count([]), before + 1)

    def test_m2o_required_blocking(self):
        cat_ep = self._make_endpoint(
            'rel_cat_c', 'kw.api.test.category',
            [{'field': 'name'}, {'field': 'code'}])
        self._make_endpoint('rel_m2o_req', 'kw.api.test.parent', [
            {'field': 'name'}, {'field': 'ref'},
            {'field': 'category_id', 'data_endpoint_id': cat_ep.id,
             'inbound_relation_mode': 'create'}])
        resp = self._post('rel_m2o_req', {
            'name': 'P', 'ref': 'cat_req_block',
            'category_id': {'code': 'x'}})
        self.assertEqual(resp.status_code, 422)
        self.assertIn('name', resp.json()['error']['message'])
        self.assertFalse(self.Parent.search([('ref', '=', 'cat_req_block')]))

    def test_main_required_maps_to_422(self):
        self._make_endpoint('rel_main_req', 'kw.api.test.parent', [
            {'field': 'name'}, {'field': 'ref'}])
        resp = self._post('rel_main_req', {'ref': 'no_name'})
        self.assertEqual(resp.status_code, 422)
        self.assertEqual(resp.json()['error']['code'], 'validation_error')
        self.assertFalse(self.Parent.search([('ref', '=', 'no_name')]))

    def test_inbound_allowlist_blocks_unconfigured_field(self):
        line_ep = self._make_endpoint(
            'rel_line_f', 'kw.api.test.line', [{'field': 'name'}])
        self._make_endpoint('rel_allow', 'kw.api.test.parent', [
            {'field': 'name'},
            {'field': 'line_ids', 'data_endpoint_id': line_ep.id}])
        resp = self._post('rel_allow', {
            'name': 'P', 'line_ids': [{'name': 'L', 'code': 'HACK'}]})
        self.assertEqual(resp.status_code, 200)
        parent = self.Parent.browse(resp.json()['content']['id'])
        self.assertEqual(parent.line_ids.name, 'L')
        self.assertFalse(parent.line_ids.code)

    def test_o2m_foreign_id_rejected(self):
        line_ep = self._make_endpoint(
            'rel_line_g', 'kw.api.test.line', [{'field': 'name'}])
        self._make_endpoint('rel_o2m_foreign', 'kw.api.test.parent', [
            {'field': 'name'},
            {'field': 'line_ids', 'data_endpoint_id': line_ep.id}])
        owner = self.Parent.create(
            {'name': 'Owner', 'line_ids': [(0, 0, {'name': 'mine'})]})
        victim_line = owner.line_ids
        target = self.Parent.create({'name': 'Target'})
        resp = self._post('rel_o2m_foreign', {
            'line_ids': [{'id': victim_line.id, 'name': 'hacked'}]},
            obj_id=target.id)
        self.assertEqual(resp.status_code, 422)
        self.assertEqual(victim_line.name, 'mine')

    def test_inline_create_requires_data_endpoint(self):
        self._make_endpoint('rel_no_dep', 'kw.api.test.parent', [
            {'field': 'name'}, {'field': 'ref'},
            {'field': 'category_id', 'inbound_relation_mode': 'create'}])
        before = self.Category.search_count([])
        resp = self._post('rel_no_dep', {
            'name': 'P', 'ref': 'no_dep', 'category_id': {'name': 'X'}})
        self.assertEqual(resp.status_code, 422)
        self.assertEqual(self.Category.search_count([]), before)
        self.assertFalse(self.Parent.search([('ref', '=', 'no_dep')]))

    def test_m2o_find_update_or_create_without_data_endpoint_blocks_extra(
            self):
        cat = self.Category.create({'name': 'Orig', 'code': 'FUC1'})
        self._make_endpoint('rel_m2o_fuc', 'kw.api.test.parent', [
            {'field': 'name'},
            {'field': 'category_id',
             'inbound_relation_mode': 'find_update_or_create',
             'match_field': 'code'}])
        resp = self._post('rel_m2o_fuc', {
            'name': 'P',
            'category_id': {'code': 'FUC1', 'name': 'Hacked'}})
        self.assertEqual(resp.status_code, 422)
        self.assertEqual(resp.json()['error']['code'], 'validation_error')
        self.assertEqual(cat.name, 'Orig')

    def test_m2o_find_update_or_create_match_only_succeeds(self):
        cat = self.Category.create({'name': 'Orig', 'code': 'FUC2'})
        self._make_endpoint('rel_m2o_fuc_ok', 'kw.api.test.parent', [
            {'field': 'name'},
            {'field': 'category_id',
             'inbound_relation_mode': 'find_update_or_create',
             'match_field': 'code'}])
        resp = self._post('rel_m2o_fuc_ok', {
            'name': 'P', 'category_id': {'code': 'FUC2'}})
        self.assertEqual(resp.status_code, 200)
        parent = self.Parent.browse(resp.json()['content']['id'])
        self.assertEqual(parent.category_id, cat)
        self.assertEqual(cat.name, 'Orig')

    def test_m2m_link_without_data_endpoint_blocks_extra_field(self):
        tag = self.Tag.create({'name': 'Orig', 'code': 'LNK1'})
        self._make_endpoint('rel_m2m_link_fuc', 'kw.api.test.parent', [
            {'field': 'name'},
            {'field': 'tag_ids', 'inbound_relation_mode': 'link',
             'match_field': 'code'}])
        resp = self._post('rel_m2m_link_fuc', {
            'name': 'P', 'tag_ids': [{'code': 'LNK1', 'name': 'Hacked'}]})
        self.assertEqual(resp.status_code, 422)
        self.assertEqual(resp.json()['error']['code'], 'validation_error')
        self.assertEqual(tag.name, 'Orig')

    def test_m2m_link_match_only_succeeds(self):
        tag = self.Tag.create({'name': 'Orig', 'code': 'LNK2'})
        self._make_endpoint('rel_m2m_link_fuc_ok', 'kw.api.test.parent', [
            {'field': 'name'},
            {'field': 'tag_ids', 'inbound_relation_mode': 'link',
             'match_field': 'code'}])
        resp = self._post('rel_m2m_link_fuc_ok', {
            'name': 'P', 'tag_ids': [{'code': 'LNK2'}]})
        self.assertEqual(resp.status_code, 200)
        parent = self.Parent.browse(resp.json()['content']['id'])
        self.assertEqual(parent.tag_ids.ids, [tag.id])
        self.assertEqual(tag.name, 'Orig')

    def test_o2m_sync_without_data_endpoint_blocks_extra_field_on_match(
            self):
        parent = self.Parent.create({
            'name': 'P', 'line_ids': [
                (0, 0, {'name': 'Orig', 'code': 'SYN1'})]})
        line = parent.line_ids
        self._make_endpoint('rel_o2m_sync_fuc', 'kw.api.test.parent', [
            {'field': 'name'},
            {'field': 'line_ids', 'inbound_relation_mode': 'sync',
             'match_field': 'code'}])
        resp = self._post('rel_o2m_sync_fuc', {
            'line_ids': [{'code': 'SYN1', 'name': 'Hacked'}]},
            obj_id=parent.id)
        self.assertEqual(resp.status_code, 422)
        self.assertEqual(resp.json()['error']['code'], 'validation_error')
        self.assertEqual(line.name, 'Orig')

    def test_o2m_sync_match_only_succeeds(self):
        parent = self.Parent.create({
            'name': 'P', 'line_ids': [
                (0, 0, {'name': 'Orig', 'code': 'SYN2'})]})
        line = parent.line_ids
        self._make_endpoint('rel_o2m_sync_fuc_ok', 'kw.api.test.parent', [
            {'field': 'name'},
            {'field': 'line_ids', 'inbound_relation_mode': 'sync',
             'match_field': 'code'}])
        resp = self._post('rel_o2m_sync_fuc_ok', {
            'line_ids': [{'code': 'SYN2'}]}, obj_id=parent.id)
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(line.exists())
        self.assertEqual(line.name, 'Orig')
