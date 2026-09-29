import json

from odoo.tests import tagged
from odoo.tests.common import HttpCase

SWAGGER_PATHS = ('/kw_api/swagger/', '/kw_api/swagger/swagger.json')


@tagged('post_install', '-at_install')
class TestSwaggerAccessGroups(HttpCase):

    def setUp(self):
        super().setUp()
        self.password = 'Password123!'  # nosec B105

    def _create_user(self, login, group_xmlids):
        return self.env['res.users'].sudo().create({
            'name': login,
            'login': login,
            'password': self.password,
            'group_ids': [(6, 0, [
                self.env.ref(xid).id for xid in group_xmlids])],
        })

    def _status_for(self, login):
        self.authenticate(login, self.password)
        statuses = {}
        for path in SWAGGER_PATHS:
            resp = self.url_open(self.base_url() + path)
            statuses[path] = resp.status_code
        return statuses

    def test_user_without_kw_api_group_gets_403(self):
        self._create_user(
            'swagger_no_group_user', ['base.group_portal'])
        statuses = self._status_for('swagger_no_group_user')
        for path, code in statuses.items():
            self.assertEqual(
                code, 403,
                'user without kw_api.* groups must get 403 on %s' % path)

    def test_group_kw_api_user_gets_200_and_full_spec(self):
        self._create_user('swagger_api_user', [
            'base.group_user', 'kw_api.group_kw_api_user'])
        self.authenticate('swagger_api_user', self.password)

        ui_resp = self.url_open(self.base_url() + '/kw_api/swagger/')
        self.assertEqual(ui_resp.status_code, 200)

        json_resp = self.url_open(
            self.base_url() + '/kw_api/swagger/swagger.json')
        self.assertEqual(json_resp.status_code, 200)
        spec = json.loads(json_resp.content.decode('utf-8'))
        self.assertEqual(spec.get('openapi'), '3.0.0')
        self.assertIn('paths', spec)

    def test_group_kw_api_manager_gets_200(self):
        self._create_user('swagger_api_manager', [
            'base.group_user', 'kw_api.group_kw_api_manager'])
        statuses = self._status_for('swagger_api_manager')
        for path, code in statuses.items():
            self.assertEqual(code, 200, path)

    def test_group_kw_api_admin_gets_200(self):
        self._create_user('swagger_api_admin', [
            'base.group_user', 'kw_api.group_kw_api_admin'])
        statuses = self._status_for('swagger_api_admin')
        for path, code in statuses.items():
            self.assertEqual(code, 200, path)

    def test_group_system_gets_200_via_implied_ids(self):
        self._create_user('swagger_group_system', [
            'base.group_user', 'base.group_system'])
        statuses = self._status_for('swagger_group_system')
        for path, code in statuses.items():
            self.assertEqual(code, 200, path)
