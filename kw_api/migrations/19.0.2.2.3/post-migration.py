import logging

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    cr.execute("SELECT to_regclass('kw_api_key_reveal') IS NOT NULL")
    table_existed = cr.fetchone()[0]
    cr.execute('DROP TABLE IF EXISTS kw_api_key_reveal CASCADE')
    if table_existed:
        _logger.info(
            'kw_api_key_reveal table dropped: kw.api.key.reveal is now an '
            'AbstractModel, plaintext API keys are no longer persisted to '
            'the database')

    cr.execute("""
        SELECT res_id FROM ir_model_data
        WHERE module = 'kw_api' AND name = 'log_source_api'
    """)
    row = cr.fetchone()
    if not row:
        return
    source_id = row[0]
    cr.execute("""
        UPDATE kw_http_request_log_source SET rate_limit_per_minute = 60
        WHERE id = %s AND rate_limit_per_minute = 0
    """, [source_id])
    if cr.rowcount:
        _logger.info(
            'kw_api log_source_api rate_limit_per_minute set to 60 '
            '(was disabled)')
