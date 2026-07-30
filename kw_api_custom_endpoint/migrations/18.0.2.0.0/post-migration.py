import logging
import os
from base64 import b64encode

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    cr.execute("""
        SELECT column_name FROM information_schema.columns
        WHERE table_name = 'kw_api_custom_endpoint'
        AND column_name IN ('logging_is_required', 'log_expire_days')
    """)
    legacy_columns = {row[0] for row in cr.fetchall()}

    select_extra = ''
    if 'logging_is_required' in legacy_columns:
        select_extra += ', logging_is_required'
    if 'log_expire_days' in legacy_columns:
        select_extra += ', log_expire_days'

    query = f"""
        SELECT id, api_name{select_extra} FROM kw_api_custom_endpoint
        WHERE kw_http_request_log_source_id IS NULL
    """  # nosec B608
    cr.execute(query)
    rows = cr.fetchall()
    for row in rows:
        endpoint_id, api_name = row[0], row[1]
        is_log_enabled = True
        retention = 30
        idx = 2
        if 'logging_is_required' in legacy_columns:
            is_log_enabled = bool(row[idx])
            idx += 1
        if 'log_expire_days' in legacy_columns:
            retention = int(row[idx] or 30)
        source_name = '{}_{}'.format(
            api_name, b64encode(os.urandom(6)).decode('utf-8'))
        cr.execute("""
            INSERT INTO kw_http_request_log_source
                (name, active, sequence, is_log_enabled,
                 log_retention_period, body_text_log_limit, type)
            VALUES (%s, TRUE, 1, %s, %s, 100, 'json')
            RETURNING id
        """, (source_name, is_log_enabled, retention))
        source_id = cr.fetchone()[0]
        cr.execute("""
            UPDATE kw_api_custom_endpoint
            SET kw_http_request_log_source_id = %s,
                respect_acl = FALSE
            WHERE id = %s
        """, (source_id, endpoint_id))
    if rows:
        _logger.info(
            'kw_api_custom_endpoint: created %s log sources, '
            'respect_acl disabled for existing endpoints '
            '(review and enable per endpoint)', len(rows))
