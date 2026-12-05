
import logging

import json
from odoo import _, http
from odoo.addons.kw_api.tools import str2bool
from odoo.exceptions import AccessError
from odoo.addons.kw_api_custom_endpoint.models.custom_endpoint import (
    OPERATOR_MAP, SPECIAL_OPERATOR_MAP, RELATION_TTYPES,
)
from odoo.addons.kw_api_custom_endpoint.controllers.custom_endpoint import (
    CustomEndpointController,
)
from odoo.http import request
from .base_endpoints import BASE_ENDPOINTS, ENDPOINT_ATTRS

_logger = logging.getLogger(__name__)

SCALAR_SCHEMA = {
    'char': {'type': 'string'},
    'text': {'type': 'string'},
    'html': {'type': 'string'},
    'integer': {'type': 'integer'},
    'float': {'type': 'number', 'format': 'float'},
    'monetary': {'type': 'number'},
    'boolean': {'type': 'boolean'},
    'date': {'type': 'string', 'format': 'date'},
    'datetime': {'type': 'string', 'format': 'date-time'},
    'many2one_reference': {'type': 'integer'},
}

WRITE_DATE_SCHEMA = {'type': 'string', 'format': 'date-time'}


class SwaggerController(CustomEndpointController):

    @staticmethod
    def _check_swagger_access():
        if not request.env.user.has_group('kw_api.group_kw_api_user'):
            raise AccessError(_(
                'You are not allowed to access the Swagger documentation.'))

    @http.route('/kw_api/swagger/', auth='user', website=True)
    def swagger_ui(self, **kwargs):
        self._check_swagger_access()
        return request.render('kw_api_swagger.swagger_ui_template')

    @http.route('/kw_api/swagger/swagger.json', auth='user', methods=['GET'])
    def openapi(self, **kw):
        self._check_swagger_access()
        icp = request.env['ir.config_parameter'].sudo()
        paths = {}
        if str2bool(icp.get_param('kw_api_swagger.show_base_endpoints')):
            paths.update(BASE_ENDPOINTS)
        base_url = icp.get_param('web.base.url')
        endpoint_ids = request.env['kw.api.custom.endpoint'].sudo().search([])
        paths.update(self.get_custom_endpoint_paths(endpoint_ids))
        result = {
            "openapi": "3.0.0",
            "info": {
                "title": "Swagger API documentation",
                "description": "KW Api",
                "version": "1.0"
            },
            "servers": [{"url": f"{base_url}"}],
            "components": {
                "securitySchemes": {
                    "BearerAuth": {
                        "type": "http",
                        "scheme": "bearer",
                        "description": "Bearer token authentication. "
                        "Use any active <kw.api.key> or <kw.api.token>"
                    }
                }
            },
            "security": [{"BearerAuth": []}],
            "paths": paths
        }
        return http.request.make_response(
            json.dumps(result), headers={'Content-Type': 'application/json'}
        )

    # -- declarative schema generation -----------------------------------

    @staticmethod
    def _oa_scalar_schema(field):
        ttype = field.model_field_id.ttype
        if ttype == 'selection':
            schema = {'type': 'string'}
            try:
                model = request.env[field.endpoint_id.model_id.model]
                selection = model._fields[field.name].selection
                if isinstance(selection, (list, tuple)):
                    schema['enum'] = [s[0] for s in selection]
            except Exception as e:  # noqa: BLE001
                _logger.debug('selection enum unavailable: %s', e)
            return schema
        return dict(SCALAR_SCHEMA.get(ttype, {'type': 'string'}))

    def _oa_field_output_schema(self, field, seen):
        ttype = field.model_field_id.ttype
        if field.kind == 'eval':
            return {}
        if ttype in RELATION_TTYPES:
            rd = field.relation_display
            endpoint = field.data_endpoint_id
            if rd == 'pure_id':
                inner = {'type': 'integer'}
            elif rd == 'id_only':
                inner = {'type': 'object',
                         'properties': {'id': {'type': 'integer'}}}
            elif rd == 'id_name':
                inner = {'type': 'object', 'properties': {
                    'id': {'type': 'integer'},
                    'name': {'type': 'string'}}}
            elif rd == 'id_date':
                inner = {'type': 'object', 'properties': {
                    'id': {'type': 'integer'},
                    'write_date': dict(WRITE_DATE_SCHEMA)}}
            elif rd == 'id_name_date':
                inner = {'type': 'object', 'properties': {
                    'id': {'type': 'integer'},
                    'name': {'type': 'string'},
                    'write_date': dict(WRITE_DATE_SCHEMA)}}
            elif endpoint:
                inner = self._oa_record_schema(endpoint, seen, top=False)
            else:
                inner = {'type': 'object'}
            if ttype == 'many2one':
                return inner
            return {'type': 'array', 'items': inner}
        return self._oa_scalar_schema(field)

    def _oa_record_schema(self, endpoint, seen, top=True):
        if endpoint.id in seen:
            return {'type': 'object'}
        seen = seen | {endpoint.id}
        properties = {'id': {'type': 'integer'}}
        if top:
            properties['write_date'] = dict(WRITE_DATE_SCHEMA)
        for f in endpoint.field_ids:
            properties[f.outbound_name] = self._oa_field_output_schema(
                f, seen)
        return {'type': 'object', 'properties': properties}

    def get_field_input_schema(self, endpoint_field):
        """Input schema for one field, keyed by its Odoo type. Works for
        both ir.model.fields and kw.api.custom.endpoint.field (both expose
        ``ttype``)."""
        schema_map = {
            'char': {'type': 'string', 'example': 'string'},
            'text': {'type': 'string', 'example': 'string'},
            'html': {'type': 'string', 'example': 'string'},
            'integer': {'type': 'integer', 'example': 123},
            'float': {'type': 'number', 'format': 'float', 'example': 123.45},
            'monetary': {'type': 'number', 'example': 123.45},
            'boolean': {'type': 'boolean', 'example': True},
            'date': {'type': 'string', 'format': 'date',
                     'example': '2024-12-31'},
            'datetime': {'type': 'string', 'format': 'date-time',
                         'example': '2024-12-31T23:59:59Z'},
            'many2one': {'type': 'integer', 'example': 123},
            'selection': {'type': 'string', 'example': 'selection_value'},
            'one2many': {
                'type': 'array',
                'items': {'type': 'object',
                          'properties': {'id': {
                              'type': 'integer',
                              'description': 'Optional: include for updates, '
                              'omit for new records'}},
                          'additionalProperties': True},
                'example': [
                    {'name': 'New Record', 'field': 'value'},
                    {'id': 5, 'name': 'Updated Record', 'int_field': 200.0}]},
            'many2many': {
                'type': 'array',
                'items': {'type': 'object',
                          'properties': {'id': {
                              'type': 'integer',
                              'description': 'Optional: include for updates, '
                              'omit for new records'}},
                          'additionalProperties': True},
                'example': [
                    {'name': 'New Related Record'},
                    {'id': 3, 'name': 'Update Existing Record'}]},
        }
        return schema_map.get(
            endpoint_field.ttype, {'type': 'string', 'example': 'string'})

    def _oa_input_schema(self, endpoint):
        if endpoint.request_schema:
            try:
                return json.loads(endpoint.request_schema)
            except ValueError as e:
                _logger.debug('invalid request_schema: %s', e)
        if endpoint.kind != 'fields':
            return {'type': 'object'}
        properties = {
            f.inbound_name: self.get_field_input_schema(f)
            for f in endpoint.field_ids.filtered(lambda x: x.is_changeable)}
        return {'type': 'object', 'properties': properties}

    def _oa_response_schema(self, endpoint, attr):
        if attr.get('api_method') == 'delete':
            return {'type': 'object',
                    'properties': {'message': {'type': 'string'}}}
        if endpoint.kind != 'fields':
            record = {'type': 'object'}
        else:
            record = self._oa_record_schema(endpoint, set(), top=True)
        is_list = attr.get('api_method') == 'get' \
            and not attr.get('is_need_api_field')
        if is_list:
            properties = {
                'content': {'type': 'array', 'items': record},
                'code': {'type': 'string'}}
            if endpoint.is_paginated:
                properties.update({
                    'totalElements': {'type': 'integer'},
                    'totalPages': {'type': 'integer'},
                    'numberOfElements': {'type': 'integer'},
                    'number': {'type': 'integer'},
                    'last': {'type': 'boolean'}})
            return {'type': 'object', 'properties': properties}
        return {'type': 'object', 'properties': {
            'content': record, 'code': {'type': 'string'}}}

    @staticmethod
    def _oa_error_schema(message, nested=True, flat=False):
        inner = {'type': 'object', 'properties': {
            'code': {'type': 'string'},
            'message': {'type': 'string', 'example': message}}}
        if flat:
            schema = inner
        else:
            schema = {'type': 'object', 'properties': {'error': inner}}
        return {'content': {'application/json': {'schema': schema}}}

    def _oa_error_responses(self, endpoint, attr):
        responses = {
            '400': {'description': 'Bad Request (Invalid request)',
                    **self._oa_error_schema('Invalid request')},
        }
        if endpoint.is_token_required or endpoint.is_api_key_required:
            responses['401'] = {
                'description': 'Unauthorized',
                **self._oa_error_schema('No or invalid credentials',
                                        flat=True)}
        dc_403 = attr.get('description_in_403')
        if dc_403:
            responses['403'] = {
                'description': dc_403,
                **self._oa_error_schema('403: %s' % dc_403)}
        if attr.get('is_required_body') and endpoint.request_schema:
            responses['422'] = {
                'description': 'Validation error (request schema)',
                **self._oa_error_schema('validation_error')}
        return responses

    @staticmethod
    def _swagger_search_parameters(endpoint_id):
        params = []
        searchable = endpoint_id.field_ids.filtered(
            lambda x: x.is_searchable)
        for f in searchable:
            ttype = f.model_field_id.ttype
            if ttype in RELATION_TTYPES:
                if f.data_endpoint_id:
                    subs = f.data_endpoint_id.field_ids.filtered(
                        lambda x: x.is_searchable)
                    sub_keys = ', '.join(
                        '%s__%s' % (f.outbound_name, s.outbound_name)
                        for s in subs)
                    description = (
                        'Filter by related id (e.g. %s__eq=5). '
                        'Allowed related-field search: %s'
                        % (f.outbound_name, sub_keys or 'none'))
                else:
                    description = (
                        'Filter by related id only, e.g. %s__eq=5 '
                        '(related-field search disabled)'
                        % f.outbound_name)
                schema = {'type': 'integer'}
            else:
                description = (
                    'Filter, e.g. %s__ilike=value. Operators: %s'
                    % (f.outbound_name, ', '.join(sorted(set(
                        list(OPERATOR_MAP) + list(SPECIAL_OPERATOR_MAP))))))
                schema = {'type': 'string'}
            params.append({
                'name': f.outbound_name,
                'in': 'query',
                'required': False,
                'schema': schema,
                'description': description,
            })
        return params

    def _path_parameters(self, endpoint_id, attr):
        parameters = []
        if attr.get('is_need_api_field'):
            parameters.append({
                'name': endpoint_id.model_id_field,
                'in': 'path',
                'schema': {'type': 'string'},
                'required': True})
        if attr.get('add_search_params'):
            parameters += self._swagger_search_parameters(endpoint_id)
        return parameters

    def _operation(self, endpoint_id, attr):
        operation = {
            'description': endpoint_id.name or '',
            'parameters': self._path_parameters(endpoint_id, attr),
            'security': [{'BearerAuth': []}],
            'responses': {
                '200': {
                    'description': attr.get(
                        'description_in_200', 'OK (Successfully)'),
                    'content': {'application/json': {
                        'schema': self._oa_response_schema(
                            endpoint_id, attr)}}},
                **self._oa_error_responses(endpoint_id, attr),
            },
        }
        if attr.get('is_required_body') and endpoint_id.is_json_required:
            operation['requestBody'] = {
                'required': True,
                'content': {'application/json': {
                    'schema': self._oa_input_schema(endpoint_id)}}}
        return operation

    def get_custom_endpoint_paths(self, endpoint_ids):
        paths = {}
        for endpoint_id in endpoint_ids:
            endpoint_vals = {}
            for attr in ENDPOINT_ATTRS:
                if not getattr(endpoint_id, attr.get('check_add')):
                    continue
                custom_url = attr.get('endpoint_url').replace(
                    '{API_URL}', endpoint_id.api_name).replace(
                    '{API_ID_FIELD}', endpoint_id.model_id_field)
                operation = {attr.get('api_method'): self._operation(
                    endpoint_id, attr)}
                if custom_url in endpoint_vals:
                    endpoint_vals[custom_url].update(operation)
                else:
                    endpoint_vals[custom_url] = operation
            paths.update(endpoint_vals)
        return dict(paths)
