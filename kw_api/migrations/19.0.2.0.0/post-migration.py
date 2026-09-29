import logging

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    cr.execute("""
        SELECT key, value FROM ir_config_parameter
        WHERE key IN ('kw_api.kw_api_is_log_enabled',
                      'kw_api.kw_api_text_log_limit',
                      'kw_api.kw_api_log_storage_days')
    """)
    params = dict(cr.fetchall())

    cr.execute("""
        SELECT res_id FROM ir_model_data
        WHERE module = 'kw_api' AND name = 'log_source_api'
    """)
    row = cr.fetchone()
    if row:
        source_id = row[0]
        updates = []
        values = []
        if 'kw_api.kw_api_is_log_enabled' in params:
            updates.append('is_log_enabled = %s')
            values.append(
                params['kw_api.kw_api_is_log_enabled']
                not in ('False', '0', ''))
        if 'kw_api.kw_api_text_log_limit' in params:
            updates.append('body_text_log_limit = %s')
            values.append(int(params['kw_api.kw_api_text_log_limit']))
        if 'kw_api.kw_api_log_storage_days' in params:
            updates.append('log_retention_period = %s')
            values.append(int(params['kw_api.kw_api_log_storage_days']))
        if updates:
            values.append(source_id)
            cr.execute(
                'UPDATE kw_http_request_log_source SET '  # nosec B608
                + ', '.join(updates) + ' WHERE id = %s', values)
            _logger.info('kw_api log source updated from legacy params')

    cr.execute("""
        DELETE FROM ir_config_parameter
        WHERE key IN ('kw_api.kw_api_is_log_enabled',
                      'kw_api.kw_api_text_log_limit',
                      'kw_api.kw_api_log_storage_days')
    """)

    cr.execute("DROP TABLE IF EXISTS kw_api_log CASCADE")
    _logger.info('legacy kw_api_log table dropped')
