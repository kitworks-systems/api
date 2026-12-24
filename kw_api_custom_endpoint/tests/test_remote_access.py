import json

from odoo.tests.common import (
    HttpCase, new_test_user, tagged, xmlrpclib)

ENDPOINT_MODEL = 'kw.api.custom.endpoint'
FIELD_MODEL = 'kw.api.custom.endpoint.field'
DEFAULT_M2M_MODEL = 'kw.api.custom.endpoint.field.default.m2m'
WIZARD_MODEL = 'kw.api.custom.endpoint.import.wizard'
PRIVATE_CALLS = {
    ENDPOINT_MODEL: {
        'api_get_data': [[]],
        'api_get_field_value': [False, 'name'],
        'api_get_inbound_field_pairs': [False],
        'api_get_outbound_field_pairs': [False],
        'api_get_record_value': [False],
        'api_user_id': [False],
        'change': [False],
        'data_response': [False],
        'delete': [False],
        'get_missing_required_fields': [{}],
        'get_own_domain': [],
        'get_requested_domain': [False],
        'get_search_field_map': [],
        'response': [False],
        'routing_params': [],
        'validate_request_body': [False],
    },
    FIELD_MODEL: {
        'api_get_field_value': [False],
        'get_default_value': [],
        'kw_match_field': [],
    },
}
REMOTE_METHODS = {
    ENDPOINT_MODEL: {
        'action_export_json', 'action_view_logs', 'check_model_id_field',
        'create', 'onchange_model_id', 'unlink', 'write'},
    FIELD_MODEL: {'create', 'unlink', 'write'},
    DEFAULT_M2M_MODEL: {'create', 'unlink', 'write'},
    WIZARD_MODEL: {'action_import'},
}
BUTTONS = ('action_export_json', 'action_view_logs')
USER_GROUPS = {
    'endpoint_portal': 'base.group_portal',
    'endpoint_internal': 'base.group_user',
    'endpoint_api_user': 'base.group_user,kw_api.group_kw_api_user',
    'endpoint_admin': 'base.group_system,kw_api.group_kw_api_admin',
}


@tagged('post_install', '-at_install')
class TestEndpointRemoteAccess(HttpCase):

    def setUp(self):
        super().setUp()
        self.users = {
            login: new_test_user(self.env, login=login, groups=groups)
            for login, groups in USER_GROUPS.items()
        }
        endpoint = self.env[ENDPOINT_MODEL].create({
            'name': 'Remote access',
            'api_name': 'remote_access',
            'model_id': self.env.ref('base.model_res_partner').id,
            'field_ids': [(0, 0, {
                'model_field_id':
                    self.env.ref('base.field_res_partner__name').id,
            })],
        })
        self.records = {
            ENDPOINT_MODEL: endpoint,
            FIELD_MODEL: endpoint.field_ids,
        }

    @staticmethod
    def _private_message(model, method):
        return (f"Private methods (such as '{model}.{method}') "
                "cannot be called remotely.")

    def _call_kw(self, model, method, args):
        return self.url_open(
            '/web/dataset/call_kw',
            data=json.dumps({'params': {
                'model': model,
                'method': method,
                'args': args,
                'kwargs': {},
            }}),
            headers={'Content-Type': 'application/json'},
        ).json()

    def test_every_public_method_is_listed(self):
        for model, remote in REMOTE_METHODS.items():
            with self.subTest(model=model):
                declared = {
                    name
                    for cls in type(self.env[model]).mro()
                    if cls.__module__.startswith(
                        'odoo.addons.kw_api_custom_endpoint.')
                    for name, value in vars(cls).items()
                    if not name.startswith('_') and callable(value)
                }
                self.assertEqual(
                    declared, remote | set(PRIVATE_CALLS.get(model, {})))

    def test_call_kw_is_refused(self):
        for login in USER_GROUPS:
            self.authenticate(login, login)
            for model, calls in PRIVATE_CALLS.items():
                for method, args in calls.items():
                    with self.subTest(
                            login=login, model=model, method=method):
                        response = self._call_kw(
                            model, method,
                            [self.records[model].ids, *args])
                        self.assertIn('error', response)
                        error = response['error']['data']
                        self.assertEqual(
                            error['name'], 'odoo.exceptions.AccessError')
                        self.assertEqual(
                            error['message'],
                            self._private_message(model, method))

    def test_xmlrpc_execute_kw_is_refused(self):
        for login, user in self.users.items():
            for model, calls in PRIVATE_CALLS.items():
                for method, args in calls.items():
                    with self.subTest(
                            login=login, model=model, method=method):
                        with self.assertRaises(
                                xmlrpclib.Fault) as fault:
                            self.xmlrpc_object.execute_kw(
                                self.env.cr.dbname, user.id, login,
                                model, method,
                                [self.records[model].ids, *args])
                        self.assertEqual(
                            fault.exception.faultString,
                            self._private_message(model, method))

    def test_form_buttons_stay_available_to_api_admin(self):
        self.authenticate('endpoint_admin', 'endpoint_admin')
        for method in BUTTONS:
            with self.subTest(method=method):
                response = self._call_kw(
                    ENDPOINT_MODEL, method,
                    [self.records[ENDPOINT_MODEL].ids])
                self.assertNotIn('error', response)

    def test_form_buttons_follow_access_rights(self):
        for login in ('endpoint_portal', 'endpoint_internal'):
            self.authenticate(login, login)
            for method in BUTTONS:
                with self.subTest(login=login, method=method):
                    response = self._call_kw(
                        ENDPOINT_MODEL, method,
                        [self.records[ENDPOINT_MODEL].ids])
                    self.assertIn('error', response)
                    self.assertEqual(
                        response['error']['data']['name'],
                        'odoo.exceptions.AccessError')

    def test_orm_overrides_follow_access_rights(self):
        field = self.records[FIELD_MODEL]
        item = self.env[DEFAULT_M2M_MODEL].create({'field_id': field.id})
        calls = (
            (FIELD_MODEL, 'unlink', [field.ids]),
            (DEFAULT_M2M_MODEL, 'create', [[{'field_id': field.id}]]),
            (DEFAULT_M2M_MODEL, 'write', [item.ids, {'sequence': 1}]),
            (DEFAULT_M2M_MODEL, 'unlink', [item.ids]),
        )
        for login in (
                'endpoint_portal', 'endpoint_internal', 'endpoint_api_user'):
            self.authenticate(login, login)
            for model, method, args in calls:
                with self.subTest(login=login, model=model, method=method):
                    response = self._call_kw(model, method, args)
                    self.assertIn('error', response)
                    self.assertEqual(
                        response['error']['data']['name'],
                        'odoo.exceptions.AccessError')
