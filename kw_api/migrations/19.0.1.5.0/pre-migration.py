import logging

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    cr.execute("""
        UPDATE kw_api_token SET
            name = encode(sha256(convert_to(name, 'UTF8')), 'hex'),
            refresh_token =
                encode(sha256(convert_to(refresh_token, 'UTF8')), 'hex')
        WHERE name IS NOT NULL
    """)
    _logger.info('kw_api_token hashed: %s rows', cr.rowcount)

    cr.execute("""
        ALTER TABLE kw_api_key ADD COLUMN IF NOT EXISTS api_key_hash varchar
    """)
    cr.execute("""
        UPDATE kw_api_key SET
            api_key_hash = encode(sha256(convert_to(api_key, 'UTF8')), 'hex'),
            api_key = left(api_key, 4) || '...' || right(api_key, 4)
        WHERE api_key IS NOT NULL AND api_key_hash IS NULL
    """)
    _logger.info('kw_api_key hashed: %s rows', cr.rowcount)

    cr.execute("""
        ALTER TABLE kw_api_key
        DROP CONSTRAINT IF EXISTS kw_api_key_api_key_uniq
    """)
