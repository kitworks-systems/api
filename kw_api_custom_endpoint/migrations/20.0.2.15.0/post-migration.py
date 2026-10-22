import logging

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    # Since 20.0 ``pytz`` is not available in the safe_eval sandbox anymore
    # and is not exposed to code snippets / eval fields: ``timezone``
    # (zoneinfo.ZoneInfo) is provided instead, the same as in server
    # actions. Stored code can not be rewritten reliably, so only report it.
    cr.execute("""
        SELECT api_name FROM kw_api_custom_endpoint
        WHERE code_snippet ILIKE '%%pytz%%'
        ORDER BY api_name
    """)
    endpoints = [row[0] for row in cr.fetchall()]
    cr.execute("""
        SELECT e.api_name, f.id
        FROM kw_api_custom_endpoint_field f
        JOIN kw_api_custom_endpoint e ON e.id = f.endpoint_id
        WHERE f.eval_source ILIKE '%%pytz%%'
        ORDER BY e.api_name, f.id
    """)
    fields = ['%s (field id %s)' % row for row in cr.fetchall()]
    if endpoints or fields:
        _logger.warning(
            '"pytz" is not available in custom endpoint code anymore, '
            'use "timezone" (zoneinfo.ZoneInfo) instead. Update the code '
            'snippet of endpoints: %s; the eval source of fields: %s',
            ', '.join(endpoints) or '-', ', '.join(fields) or '-')
