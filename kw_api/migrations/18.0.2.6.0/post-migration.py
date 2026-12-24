import logging

_logger = logging.getLogger(__name__)

# kept here on purpose: a migration must not depend on later code changes
MIN_TOKEN_BYTES = 32


def _raise_token_length(cr):
    """Raise a stored token length below the new minimum, otherwise the
    constraint refuses every save of the Settings form."""
    cr.execute("""
        SELECT value FROM ir_config_parameter
        WHERE key = 'kw_api.kw_api_token_length'
    """)
    row = cr.fetchone()
    if not row:
        return
    try:
        token_length = int(row[0])
    except (TypeError, ValueError):
        _logger.warning(
            'kw_api.kw_api_token_length is not a number (%r), left as is; '
            'set "Token length" in API settings', row[0])
        return
    if token_length >= MIN_TOKEN_BYTES:
        return
    cr.execute("""
        UPDATE ir_config_parameter SET value = %s
        WHERE key = 'kw_api.kw_api_token_length'
    """, (str(MIN_TOKEN_BYTES),))
    _logger.warning(
        'kw_api.kw_api_token_length raised from %s to the minimum of %s',
        token_length, MIN_TOKEN_BYTES)


def migrate(cr, version):
    _raise_token_length(cr)
    cr.execute("""
        DELETE FROM ir_config_parameter
        WHERE key = 'kw_api.kw_api_key_attachment_required'
        RETURNING value
    """)
    row = cr.fetchone()
    was_required = bool(row) and (row[0] or '').strip().lower() in (
        '1', 'true', 'yes', 'on')
    if not was_required:
        _logger.warning(
            'kw_api attachment routes (/kw_api/attachment, /kw_api/image) '
            'were public on this database and now require an API key; '
            'enable "Public attachment access" in API settings if an '
            'integration must read attachments without a key')
