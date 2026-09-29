- OpenAPI contract generation is now fully declarative: request and
  response schemas are derived from the endpoint field configuration
  instead of executing the endpoint against live data (which was
  fragile, needed an existing record and ran real queries just to
  build the spec).
- `request_schema` (the admin-authored JSON Schema on the endpoint)
  drives the documented `requestBody`.
- response schemas are built from typed fields: id/write_date,
  selection enums, date/datetime formats, and the pagination envelope.
- relation fields are nested per `relation_display` through the
  configured data endpoint, with cycle detection.
- error responses (400/401/403/422) are documented.
- related-model search parameter documentation (S3, added in 2.2.0)
  now also covers one2many fields, not just many2one/many2many.
