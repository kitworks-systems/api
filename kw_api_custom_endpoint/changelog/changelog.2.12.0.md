- feature: inbound `binary` fields on `fields`-kind custom endpoints now
  accept a `data:` URI (`data:<mediatype>;base64,<payload>`). The prefix up
  to (and including) the comma is stripped and the base64 payload is stored
  as-is, matching what Odoo expects for a binary field. A `data:` URI is
  only decoded when it explicitly declares `;base64`; a `data:` URI without
  that marker (e.g. a plain-text data URI) is left untouched, same as any
  other opaque string
  - a plain base64 string (no `data:` prefix) is left untouched, so
    existing clients that already send raw base64 keep working unchanged
  - an `http://` or `https://` string is **rejected** with a `422
    validation_error` instead of being fetched: server-side fetch of an
    arbitrary URL supplied in the request body is a SSRF vector and is
    intentionally **not implemented**, unlike the legacy (never merged)
    `14.0-dev` `prepare_inbound_files_field` helper this behaviour is
    inspired by
  - non-string values (`False`, `None`, raw bytes) are passed through
    unchanged
