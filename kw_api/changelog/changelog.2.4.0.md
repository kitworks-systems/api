- breaking change: removed unused legacy helpers
  `kw.api.alien.prepare_inbound_x2many_data(model_name, data, **kw)` and
  `kw.api.alien.prepare_inbound_x2many_field(model_name, field_name, data,
  **kw)`; neither was called anywhere in this codebase, and their
  semantics were unsafe: for a nested line carrying an `id` they always
  emitted `(1, id, vals)` ("update the linked record"), which is fine for
  `one2many` but wrong for `many2many` (co-model records on the other
  side of a m2m are shared, so e.g. `{"category_id": [{"id": 5, "name":
  "X"}]}` would rename tag 5 globally instead of just linking it), the
  co-model was accessed via `sudo()` (bypassing its ACL), and for
  `one2many` there was no check that the given `id` actually belonged to
  the parent record. There is no drop-in replacement with the same
  signature: inbound relational payloads are now handled by
  `kw_api_custom_endpoint`'s endpoint-aware resolver
  (`custom_endpoint_inbound.py`), which maps `many2many` to `(4, id)` /
  `(6, 0, ids)` according to the endpoint's `inbound_relation_mode` and
  only emits `(1, ...)` for `one2many` after confirming the child record
  belongs to the parent, rejecting mismatches with a `422
  validation_error` instead
