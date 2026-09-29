- email alerts: log sources can notify recipients when a request is
  logged with a response code above a threshold (alert_on_error,
  alert_min_code, alert recipients)
- rate limiting: requests per minute per api key
  (kw.api.key.rate_limit_per_minute) and per client ip per log source;
  429 with Retry-After, enforced from the request log of the last
  minute (requires enabled logging)
- request body validation: dependency-free JSON Schema subset
  validator (type, required, properties, items, enum) in
  kw_api.core.schema; invalid bodies return 422 validation_error
- dispatcher maps Odoo exceptions to HTTP statuses: AccessDenied and
  AccessError to 403, MissingError to 404, UserError to 400
- Postman collection and curl quick start shipped in kw_api/doc
