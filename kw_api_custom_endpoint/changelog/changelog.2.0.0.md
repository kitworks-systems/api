- controller migrated to the new kw_api dispatcher architecture (ctx)
- each endpoint owns a kw.http.request.log.source: per-endpoint
  retention, body limit, log enablement and response format (json/xml);
  unauthorized and not-found responses are logged as well
- respect_acl flag replaces the implicit SUPERUSER fallback: new
  endpoints run with the rights of the token user, existing endpoints
  keep legacy behavior after migration until reviewed
- secure defaults for new endpoints: token required, ACL respected
- search operators refactored, transaction is rolled back on any
  failed write
- removed fields: logging_is_required (use is_log_enabled),
  log_expire_days (use log_retention_period), description
- respect_acl now also applies to function-kind endpoints (previously
  they always ran as superuser)
- CORS: OPTIONS preflight returns 204 with CORS headers when
  is_cors_required is set; error responses carry CORS headers too;
  DELETE added to Access-Control-Allow-Methods
- behavior change: POST update and DELETE with a non-existent object id
  return 400 data_error/Wrong ID instead of silent 200
- requests to unknown endpoint api_name are logged with code 404 into
  the default kw_api log source
- fixed relation_display selection default (was a "defalut" typo, the
  default never applied)
