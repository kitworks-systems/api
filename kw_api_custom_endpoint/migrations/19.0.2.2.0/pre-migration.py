import logging

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    cr.execute("""
        SELECT api_name, array_agg(id ORDER BY id), count(*)
        FROM kw_api_custom_endpoint
        WHERE api_name IS NOT NULL
        GROUP BY api_name
        HAVING count(*) > 1
    """)
    duplicates = cr.fetchall()
    if not duplicates:
        return
    lines = [
        '  api_name %r used by endpoint ids %s'
        % (api_name, ids) for api_name, ids, dummy in duplicates]
    message = (
        'Cannot add the UNIQUE(api_name) constraint on '
        'kw_api_custom_endpoint: duplicate api_name values exist. Only one '
        'endpoint per api_name is reachable at /kw_api/custom/<api_name>; '
        'the others are already dead routes. Rename or remove the '
        'duplicates below, then re-run the update:\n%s'
        % '\n'.join(lines))
    _logger.error(message)
    raise ValueError(message)
