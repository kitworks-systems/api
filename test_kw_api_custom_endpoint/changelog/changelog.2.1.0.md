- XML response format coverage (test_xml_format.py).
- function-kind endpoint ACL, CORS preflight (OPTIONS -> 204 with CORS
  headers, DELETE added to Access-Control-Allow-Methods) and 404
  handling for unknown endpoint api_name (test_cors.py,
  test_security.py).
- run-as user and api-key endpoint scope coverage: run_as_user_id
  precedence over the legacy superuser fallback, and
  kw.api.key.custom_endpoint_ids allowlist returning 403 outside of it
  (test_security.py).
- request body validation coverage: invalid bodies against an
  endpoint's request_schema return 422 validation_error
  (test_security.py).
- rate limiting coverage: 429 with Retry-After once
  rate_limit_per_minute is exceeded (test_security.py).
- code-kind endpoint coverage: safe_eval(mode=exec) snippet execution,
  KwApiError raised inside the snippet keeping its HTTP status
  (test_code_endpoint.py).
- custom route path coverage: routes without restart via the
  ir.http._generate_routing_rules override and ormcache invalidation
  (test_route_path.py).
- module description/icons added; bandit B105 false positives in tests
  suppressed with justified `# nosec`.
