import logging

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    cr.execute("""
        UPDATE kw_api_key SET api_key = NULL
        WHERE api_key_hash IS NULL AND api_key IS NOT NULL
    """)
    if cr.rowcount:
        _logger.info(
            '%s kw.api.key rows had api_key cleared: the removed '
            'create() override stored a plaintext key in the preview '
            'field and never hashed it', cr.rowcount)
