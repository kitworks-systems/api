- Swagger UI (swagger-ui-dist 5.36.0, Apache-2.0) is now bundled in
  `static/lib/swagger-ui/` instead of being loaded from
  `cdn.jsdelivr.net` with no pinned version and no integrity check, so a
  compromised CDN package can no longer run code in the Odoo origin, and
  the page works without internet access
- added tests: the report layout carries nothing from Swagger, the
  Swagger page uses the bundled assets and they are served, and
  building the specification runs no endpoint and writes no API log rows
  (`test_swagger_side_effects.py`)
- documented the attachment base endpoints as requiring an API key
  (`401` response and `BearerAuth` security), matching `kw_api` 2.6.0
  where attachment routes require an API key by default
