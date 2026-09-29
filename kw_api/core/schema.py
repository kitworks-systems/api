TYPE_MAP = {
    'object': dict,
    'array': list,
    'string': str,
    'integer': int,
    'number': (int, float),
    'boolean': bool,
    'null': type(None),
}


def validate_schema(value, schema, path='body'):
    errors = []
    _validate(value, schema or {}, path, errors)
    return errors


def _validate(value, schema, path, errors):
    expected = schema.get('type')
    if expected in TYPE_MAP:
        py_type = TYPE_MAP[expected]
        if expected in ('integer', 'number') and isinstance(value, bool) \
                or not isinstance(value, py_type):
            errors.append('%s: expected %s' % (path, expected))
            return
    if 'enum' in schema and value not in schema['enum']:
        errors.append('%s: value is not allowed' % path)
        return
    if isinstance(value, dict):
        for key in schema.get('required', ()):
            if key not in value:
                errors.append('%s.%s: required property is missing'
                              % (path, key))
        for key, sub_schema in schema.get('properties', {}).items():
            if key in value:
                _validate(value[key], sub_schema,
                          '%s.%s' % (path, key), errors)
    elif isinstance(value, list) and 'items' in schema:
        for index, item in enumerate(value):
            _validate(item, schema['items'],
                      '%s[%s]' % (path, index), errors)
