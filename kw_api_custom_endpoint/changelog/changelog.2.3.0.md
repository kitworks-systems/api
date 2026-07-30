- search hardening: related-model (m2o/m2m) search is now controlled by
  configuration. Without a data endpoint a relation is searchable by id
  only; with a data endpoint the allowed sub-fields are exactly its
  searchable fields. Client-supplied sub-paths that are not configured
  are ignored instead of being injected into the search domain.
- get_search_field_map() is the single source of allowed search keys,
  shared with the Swagger generator.
