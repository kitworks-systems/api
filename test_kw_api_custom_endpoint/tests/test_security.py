import json

from odoo.tests.common import HttpCase, tagged
from odoo.tools import mute_logger

from odoo.addons.kw_api.tools import credential_hash


@tagged('-at_install', 'post_install')
class TestEndpointSecurity(HttpCase):

    def setUp(self):
        super().setUp()
        self.password = 'Password123!'  # nosec B105
        self.user = self.env['res.users'].sudo().create({
            'name': 'Endpoint Security User',
            'login': 'endpoint_security_user',
            'password': self.password,
        })
        self.partner = self.env['res.partner'].sudo().create({
            'name': 'Security Partner'})
        Model = self.env['kw.api.test.compute'].sudo()
        self.record = Model.create({
            'name': 'sec1', 'base_value': 1, 'partner_id': self.partner.id})
        self.model = self.env['ir.model'].sudo().search(
            [('model', '=', 'kw.api.test.compute')], limit=1)
        field = self.env['ir.model.fields'].sudo().search(
            [('model', '=', 'kw.api.test.compute'),
             ('name', '=', 'name')], limit=1)
        self.endpoint = self.env['kw.api.custom.endpoint'].sudo().create({
            'name': 'Secured endpoint',
            'api_name': 'test_secured',
            'kind': 'fields',
            'is_paginated': False,
            'is_api_key_required': False,
            'is_token_required': True,  # nosec B105
            'is_log_enabled': False,
            'model_id': self.model.id,
            'field_ids': [(0, 0, {'model_field_id': field.id})],
        })

    def _get_token(self):
        resp = self.url_open(
            '/kw_api/auth/token',
            data=json.dumps({'login': self.user.login,
                             'password': self.password}),
            headers={'Content-Type': 'application/json'})
        self.assertEqual(resp.status_code, 200)
        return resp.json()['name']

    def test_defaults_secure(self):
        endpoint = self.env['kw.api.custom.endpoint'].sudo().create({
            'name': 'Defaults endpoint',
            'api_name': 'test_defaults',
            'model_id': self.model.id,
        })
        self.assertTrue(endpoint.is_token_required)
        self.assertTrue(endpoint.is_api_key_required)
        self.assertTrue(endpoint.respect_acl)

    def test_endpoint_creates_own_log_source(self):
        source = self.endpoint.kw_http_request_log_source_id
        self.assertTrue(source)
        self.assertIn('Secured endpoint', source.name)
        other = self.env['kw.api.custom.endpoint'].sudo().create({
            'name': 'Another endpoint',
            'api_name': 'test_another',
            'model_id': self.model.id,
        })
        self.assertNotEqual(
            other.kw_http_request_log_source_id, source,
            'each endpoint must own a separate log source')

    @mute_logger(
        'odoo.addons.kw_api.core.dispatcher',
        'odoo.http',
        'odoo.addons.base.models.ir_model',
    )
    def test_no_token_403_logged(self):
        self.endpoint.sudo().is_log_enabled = True
        resp = self.url_open(
            f'/kw_api/custom/test_secured/{self.record.id}')
        self.assertEqual(resp.status_code, 401)
        log = self.env['kw.http.request.log'].sudo().search(
            [('log_source_id', '=',
              self.endpoint.kw_http_request_log_source_id.id)],
            order='id DESC', limit=1)
        self.assertTrue(log, 'unauthorized request must be logged')
        self.assertEqual(log.code, '401')

    @mute_logger(
        'odoo.addons.kw_api.core.dispatcher',
        'odoo.http',
        'odoo.addons.base.models.ir_model',
    )
    def test_unknown_endpoint_404(self):
        resp = self.url_open('/kw_api/custom/no_such_endpoint')
        self.assertEqual(resp.status_code, 404)
        body = resp.json()
        self.assertEqual(body['error']['code'], 'not_found')

    def test_acl_respected_with_token(self):
        token = self._get_token()
        resp = self.url_open(
            f'/kw_api/custom/test_secured/{self.record.id}',
            headers={'Authorization': 'Bearer %s' % token})
        self.assertEqual(resp.status_code, 200,
                         'internal user passes ACL on test model')
        stored = self.env['kw.api.token'].sudo().search(
            [('name', '=', credential_hash(token))], limit=1)
        self.assertEqual(stored.user_id, self.user)

    def test_legacy_mode_bypasses_acl(self):
        self.endpoint.sudo().write({
            'respect_acl': False, 'is_token_required': False})  # nosec B105
        resp = self.url_open(
            f'/kw_api/custom/test_secured/{self.record.id}')
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual(body['content']['name'], 'sec1')

    @mute_logger(
        'odoo.addons.kw_api.core.dispatcher',
        'odoo.http',
        'odoo.addons.base.models.ir_model',
    )
    def test_unknown_endpoint_404_logged(self):
        source = self.env.ref('kw_api.log_source_api')
        resp = self.url_open('/kw_api/custom/missing_ep_log')
        self.assertEqual(resp.status_code, 404)
        log = self.env['kw.http.request.log'].sudo().search(
            [('log_source_id', '=', source.id),
             ('name', 'like', 'missing_ep_log')],
            order='id DESC', limit=1)
        self.assertTrue(log, 'unknown endpoint request must be logged')
        self.assertEqual(log.code, '404')

    @mute_logger(
        'odoo.addons.kw_api.core.dispatcher',
        'odoo.http',
        'odoo.addons.base.models.ir_model',
    )
    def test_function_endpoint_respects_acl(self):
        self.env['kw.api.custom.endpoint'].sudo().create({
            'name': 'Function endpoint',
            'api_name': 'test_function_acl',
            'kind': 'function',
            'response_function': 'api_read_system_params',
            'is_paginated': False,
            'is_api_key_required': False,
            'is_token_required': False,  # nosec B105
            'is_log_enabled': False,
            'model_id': self.model.id,
            'respect_acl': True,
        })
        resp = self.url_open('/kw_api/custom/test_function_acl')
        self.assertEqual(resp.status_code, 400,
                         'public user must not read system params')
        self.env['kw.api.custom.endpoint'].sudo().search([
            ('api_name', '=', 'test_function_acl')]).respect_acl = False
        resp = self.url_open('/kw_api/custom/test_function_acl')
        self.assertEqual(resp.status_code, 200)

    @mute_logger(
        'odoo.addons.kw_api.core.dispatcher',
        'odoo.http',
        'odoo.addons.base.models.ir_model',
    )
    def test_public_user_denied_without_run_as(self):
        self.endpoint.sudo().write({
            'is_token_required': False})  # nosec B105
        resp = self.url_open(
            f'/kw_api/custom/test_secured/{self.record.id}')
        self.assertEqual(resp.status_code, 403)
        self.assertEqual(resp.json()['error']['code'], 'access_error')

    def test_run_as_user_grants_access(self):
        self.endpoint.sudo().write({
            'is_token_required': False,  # nosec B105
            'run_as_user_id': self.user.id})
        resp = self.url_open(
            f'/kw_api/custom/test_secured/{self.record.id}')
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual(body['content']['name'], 'sec1')

    def test_run_as_user_beats_legacy_superuser(self):
        self.endpoint.sudo().write({
            'is_token_required': False,  # nosec B105
            'respect_acl': False,
            'run_as_user_id': self.user.id})
        self.assertEqual(
            self.endpoint.sudo().api_user_id(
                type('Ctx', (), {'auth': type(
                    'A', (), {'user': None})()})()),
            self.user.id)

    @mute_logger(
        'odoo.addons.kw_api.core.dispatcher',
        'odoo.http',
        'odoo.addons.base.models.ir_model',
    )
    def test_api_key_endpoint_scope(self):
        self.endpoint.sudo().write({
            'is_token_required': False,  # nosec B105
            'is_api_key_required': True,
            'respect_acl': False})
        key = self.env['kw.api.key'].sudo().create({
            'name': 'scoped key', 'code': 'scoped_key',
            'is_ip_required': False})
        plain = key._generate_api_key()
        url = f'/kw_api/custom/test_secured/{self.record.id}'
        headers = {'Authorization': 'Bearer %s' % plain}

        resp = self.url_open(url, headers=headers)
        self.assertEqual(resp.status_code, 200,
                         'key with empty scope works everywhere')

        other = self.env['kw.api.custom.endpoint'].sudo().create({
            'name': 'Other scoped endpoint',
            'api_name': 'test_other_scope',
            'model_id': self.model.id,
        })
        key.sudo().custom_endpoint_ids = [(6, 0, [other.id])]
        resp = self.url_open(url, headers=headers)
        self.assertEqual(resp.status_code, 403,
                         'key scoped to another endpoint is rejected')

        key.sudo().custom_endpoint_ids = [(6, 0, [self.endpoint.id])]
        resp = self.url_open(url, headers=headers)
        self.assertEqual(resp.status_code, 200,
                         'key scoped to this endpoint is accepted')

    def test_update_missing_id_400(self):
        self.endpoint.sudo().write({
            'is_token_required': False, 'respect_acl': False,  # nosec B105
            'is_update_enabled': True})
        resp = self.url_open(
            '/kw_api/custom/test_secured/99999999',
            data=json.dumps({'name': 'x'}),
            headers={'Content-Type': 'application/json'})
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json()['error']['code'], 'data_error')

    def test_delete_missing_id_400(self):
        self.endpoint.sudo().write({
            'is_token_required': False, 'respect_acl': False,  # nosec B105
            'is_delete_enabled': True})
        resp = self.opener.delete(
            self.base_url() + '/kw_api/custom/test_secured/99999999',
            timeout=20)
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json()['error']['code'], 'data_error')
        self.assertTrue(self.record.exists())

    def test_rate_limit_by_api_key(self):
        self.endpoint.sudo().write({
            'is_token_required': False,  # nosec B105
            'is_api_key_required': True,
            'is_log_enabled': True,
            'respect_acl': False})
        key = self.env['kw.api.key'].sudo().create({
            'name': 'limited key', 'code': 'limited_key',
            'is_ip_required': False,
            'rate_limit_per_minute': 1})
        plain = key._generate_api_key()
        url = f'/kw_api/custom/test_secured/{self.record.id}'
        headers = {'Authorization': 'Bearer %s' % plain}
        statuses = [
            self.url_open(url, headers=headers).status_code
            for dummy in range(3)]
        self.assertIn(429, statuses)

    def test_api_name_must_be_unique(self):
        from psycopg2 import IntegrityError
        with mute_logger('odoo.sql_db'), \
                self.assertRaises(IntegrityError), \
                self.env.cr.savepoint():
            self.env['kw.api.custom.endpoint'].sudo().create({
                'name': 'Duplicate api_name',
                'api_name': 'test_secured',
                'model_id': self.model.id,
            })

    def test_request_schema_validation(self):
        self.endpoint.sudo().write({
            'is_token_required': False,  # nosec B105
            'respect_acl': False,
            'is_update_enabled': True,
            'request_schema': json.dumps({
                'type': 'object',
                'required': ['name'],
                'properties': {'name': {'type': 'string'}},
            })})
        url = f'/kw_api/custom/test_secured/{self.record.id}'
        resp = self.url_open(
            url, data=json.dumps({'name': 123}),
            headers={'Content-Type': 'application/json'})
        self.assertEqual(resp.status_code, 422)
        self.assertEqual(resp.json()['error']['code'], 'validation_error')

        resp = self.url_open(
            url, data=json.dumps({}),
            headers={'Content-Type': 'application/json'})
        self.assertEqual(resp.status_code, 422)

        resp = self.url_open(
            url, data=json.dumps({'name': 'valid'}),
            headers={'Content-Type': 'application/json'})
        self.assertEqual(resp.status_code, 200)

    @mute_logger(
        'odoo.addons.kw_api.core.dispatcher',
        'odoo.http',
        'odoo.addons.base.models.ir_model',
    )
    def test_operation_forbidden_403(self):
        self.endpoint.sudo().write({
            'is_token_required': False,  # nosec B105
            'is_get_enabled': False,
            'respect_acl': False})
        resp = self.url_open(
            f'/kw_api/custom/test_secured/{self.record.id}')
        self.assertEqual(resp.status_code, 403)
        body = resp.json()
        self.assertEqual(body['error']['code'], 'forbidden')
