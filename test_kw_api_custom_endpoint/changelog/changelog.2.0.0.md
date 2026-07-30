- security test suite added (test_security.py) for the ctx-based
  dispatcher rework: respect_acl enforcement on endpoints, per-endpoint
  kw.http.request.log.source (retention, body limit, enablement),
  KwApiError-based error responses, secure defaults
  (is_token_required / respect_acl enabled).
