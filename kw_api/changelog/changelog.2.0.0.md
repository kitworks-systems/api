- Framework rewritten on the Odoo 18 Dispatcher lifecycle: KwApi class
  and kw_api_wrapper decorator are removed, endpoints receive a ctx
  (KwApiContext) keyword argument instead
- kw.api.log model removed; all requests are logged into
  kw.http.request.log via configurable log sources (kw_http_request_log)
- request transaction is no longer committed during request
  initialization; log writes run in separate transactions
- sensitive headers and auth route bodies are masked in logs
- unified Authorization: Bearer authentication; legacy Access-Token and
  Api-Key headers still accepted while kw_api.accept_legacy_headers is
  enabled (note: underscore header names are dropped by most proxies)
- CORS and OPTIONS preflight are handled by Odoo core routing
- XML response format supported via log source type
- paginated "last" flag is now correctly true on the last page
- masked header values keep a hash-derived prefix instead of plaintext
  credential characters
- login failures on /kw_api/auth/token return the same message for
  unknown login and wrong password; Odoo login cooldown applies
- boolean ir.config_parameter values are parsed with str2bool, so a
  literal 'False'/'0' stored value is no longer treated as enabled;
  kw_api.accept_legacy_headers is stored explicitly as 'True'/'False'
  and can be disabled from Settings
- KwApiError raised before the request context exists keeps its HTTP
  status instead of returning 500; IntegrityError escaping the endpoint
  returns 400
- removed legacy helper kw.api.key.get_api_key(); use
  KwApiAuth.resolve instead
- client ip is logged again (kw.http.request.log.ip); the value
  respects Odoo proxy_mode (X-Forwarded-For via ProxyFix)
- behavior change: JSON-RPC style body {"params": {...}} is no longer
  merged into endpoint kwargs; such requests are detected and reported
  with a warning in the server log
