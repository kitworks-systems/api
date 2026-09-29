- admin-controlled related-model search (S3) is now surfaced as
  documented query parameters on list endpoints: each searchable field
  is listed, related (many2one/many2many) fields document the allowed
  `field__subfield__op` filters based on the endpoint's configured
  data endpoint (or "related-field search disabled" when none is
  configured), and available comparison operators are listed for plain
  fields. `get_search_field_map()` on kw_api_custom_endpoint remains
  the single source of truth for the allowed keys.
