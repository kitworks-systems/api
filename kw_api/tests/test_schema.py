from odoo.tests.common import TransactionCase

from odoo.addons.kw_api.core.schema import validate_schema


class TestSchemaValidator(TransactionCase):

    def test_type_checks(self):
        schema = {'type': 'object', 'properties': {
            'name': {'type': 'string'},
            'qty': {'type': 'integer'},
            'price': {'type': 'number'},
            'active': {'type': 'boolean'},
            'tags': {'type': 'array', 'items': {'type': 'string'}},
        }}
        self.assertEqual(validate_schema(
            {'name': 'x', 'qty': 1, 'price': 1.5,
             'active': True, 'tags': ['a']}, schema), [])
        errors = validate_schema(
            {'name': 1, 'qty': 'x', 'price': 'x',
             'active': 'x', 'tags': 'x'}, schema)
        self.assertEqual(len(errors), 5)

    def test_bool_is_not_integer(self):
        errors = validate_schema(
            {'qty': True},
            {'type': 'object', 'properties': {
                'qty': {'type': 'integer'}}})
        self.assertEqual(len(errors), 1)

    def test_required(self):
        schema = {'type': 'object', 'required': ['name']}
        self.assertEqual(validate_schema({'name': 'x'}, schema), [])
        errors = validate_schema({}, schema)
        self.assertIn('body.name: required property is missing', errors)

    def test_enum(self):
        schema = {'type': 'object', 'properties': {
            'state': {'type': 'string', 'enum': ['draft', 'done']}}}
        self.assertEqual(validate_schema({'state': 'done'}, schema), [])
        self.assertEqual(
            len(validate_schema({'state': 'oops'}, schema)), 1)

    def test_nested(self):
        schema = {'type': 'object', 'properties': {
            'partner': {'type': 'object', 'required': ['email'],
                        'properties': {'email': {'type': 'string'}}}}}
        errors = validate_schema({'partner': {}}, schema)
        self.assertIn(
            'body.partner.email: required property is missing', errors)

    def test_not_object_body(self):
        errors = validate_schema([1, 2], {'type': 'object'})
        self.assertEqual(errors, ['body: expected object'])
