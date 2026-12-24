# Static framework endpoints (auth, attachments) are hidden from the
# Swagger documentation by default for security reasons. Set the
# ir.config_parameter kw_api_swagger.show_base_endpoints to True to
# advertise them to logged-in users browsing /kw_api/swagger/.
TOKEN_SCHEMA = {
    'type': 'object',
    'properties': {
        'name': {'type': 'string'},
        'user_id': {'type': 'integer'},
        'expire_date': {'type': 'string'},
        'is_expired': {'type': 'boolean'},
        'refresh_token': {'type': 'string'},
        'refresh_token_expire_date': {'type': 'string'},
        'is_refresh_token_expired': {'type': 'boolean'},
    },
}

BASE_ENDPOINTS = {
    '/kw_api/auth/token': {
        'post': {
            'tags': ['auth'],
            'summary': 'Issue an access token',
            'requestBody': {'required': True, 'content': {
                'application/json': {'schema': {
                    'type': 'object',
                    'required': ['login', 'password'],
                    'properties': {
                        'login': {'type': 'string'},
                        'password': {'type': 'string',
                                     'format': 'password'},
                    }}}}},
            'responses': {
                '200': {'description': 'Token issued', 'content': {
                    'application/json': {'schema': TOKEN_SCHEMA}}},
                '400': {'description': 'Wrong login / password'},
            },
        },
        'delete': {
            'tags': ['auth'],
            'summary': 'Revoke the current token',
            'security': [{'BearerAuth': []}],
            'responses': {
                '200': {'description': 'Token deleted'},
                '401': {'description': 'No or invalid token'},
            },
        },
    },
    '/kw_api/auth/token/refresh': {
        'post': {
            'tags': ['auth'],
            'summary': 'Refresh an access token',
            'requestBody': {'required': True, 'content': {
                'application/json': {'schema': {
                    'type': 'object',
                    'required': ['refreshToken'],
                    'properties': {
                        'refreshToken': {'type': 'string'},
                    }}}}},
            'responses': {
                '200': {'description': 'Token refreshed', 'content': {
                    'application/json': {'schema': TOKEN_SCHEMA}}},
                '400': {'description': 'Wrong or expired refresh token'},
            },
        },
    },
    '/kw_api/attachment': {
        'post': {
            'tags': ['attachment'],
            'summary': 'Upload a file',
            'description': 'Always requires an API key.',
            'security': [{'BearerAuth': []}],
            'requestBody': {'required': True, 'content': {
                'multipart/form-data': {'schema': {
                    'type': 'object',
                    'required': ['file'],
                    'properties': {
                        'file': {'type': 'string', 'format': 'binary'},
                    }}}}},
            'responses': {
                '200': {'description': 'File stored', 'content': {
                    'application/json': {'schema': {
                        'type': 'object',
                        'properties': {
                            'fileUrl': {'type': 'string'},
                            'id': {'type': 'integer'},
                            'originalFileName': {'type': 'string'},
                            'sizeKb': {'type': 'number'},
                        }}}}},
                '401': {'description': 'No or invalid API key'},
            },
        },
    },
    '/kw_api/attachment/{file_id}': {
        'get': {
            'tags': ['attachment'],
            'summary': 'Get file info and data',
            'description': 'Requires an API key unless "Public attachment '
                           'access" is enabled in API settings.',
            'security': [{'BearerAuth': []}],
            'parameters': [{
                'name': 'file_id', 'in': 'path', 'required': True,
                'schema': {'type': 'integer'}}],
            'responses': {
                '200': {'description': 'File info'},
                '400': {'description': 'File is missing'},
                '401': {'description': 'No or invalid API key'},
            },
        },
    },
}


ENDPOINT_ATTRS = [
    {
        'endpoint_url': '/kw_api/custom/{API_URL}',
        'check_add': 'is_list_enabled',
        'is_need_body_to_200': True,
        'description_in_403': 'List forbidden',
        'api_method': 'get',
        'add_search_params': True,
    },
    {
        'endpoint_url': '/kw_api/custom/{API_URL}/{{API_ID_FIELD}}',
        'check_add': 'is_get_enabled',
        'is_need_body_to_200': True,
        'is_need_api_field': True,
        'description_in_403': 'Get forbidden',
        'api_method': 'get',
    },
    {
        'endpoint_url': '/kw_api/custom/{API_URL}',
        'is_required_body': True,
        'check_add': 'is_create_enabled',
        'is_need_body_to_200': True,
        'description_in_403': 'Create forbidden',
        'api_method': 'post',
    },
    {
        'endpoint_url': '/kw_api/custom/{API_URL}/{{API_ID_FIELD}}',
        'check_add': 'is_update_enabled',
        'is_need_body_to_200': True,
        'is_need_api_field': True,
        'is_required_body': True,
        'description_in_403': 'Update forbidden',
        'api_method': 'post',
    },
    {
        'endpoint_url': '/kw_api/custom/{API_URL}/{{API_ID_FIELD}}',
        'check_add': 'is_delete_enabled',
        'is_need_body_to_200': False,
        'description_in_403': 'Delete forbidden',
        'api_method': 'delete',
        'is_need_api_field': True,
        'description_in_200': 'Object {Attribute} was deleted',
    },
]
