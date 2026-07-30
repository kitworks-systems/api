- unique api_name coverage: duplicate api_name is now rejected by a
  SQL constraint (test_security.py).
- admin-controlled related-model search (S3) coverage: relations are
  searchable by id only without a configured data endpoint, allowed
  sub-fields are exactly the data endpoint's searchable fields
  otherwise, and unconfigured sub-paths are ignored instead of being
  injected into the search domain (test_search_traversal.py).
- cross-database export/import coverage: "Export JSON" action and the
  Import wizard round-trip endpoints by name (model/fields by name,
  data_endpoint by api_name, run-as/alert users by login), the
  per-endpoint log source is regenerated on import, and both upsert
  and create-only import modes are covered (test_export_import.py).
- relational inbound (o2m/m2m/m2o) write modes: 14 new tests covering
  per-field inbound_relation_mode (link_update/link/create/
  find_or_create/sync) and match_field resolution, o2m _delete/_unlink
  markers and sync mode, m2m replace vs link vs inline create, m2o
  inline create/find-or-create, the required-field precheck on inline
  relation creates (422 with missing field names), and the data
  endpoint acting as the is_changeable allow-list for nested inbound
  values (test_relation_inbound.py).
