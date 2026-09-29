- test suite rewritten for the unified log: `kw.api.log` (removed from
  kw_api 18.0.2.0.0) is replaced by `kw.http.request.log` throughout;
  `test_log_process_time_computation` now creates a
  `kw.http.request.log` record against the `kw_api.log_source_api`
  source and checks `log_process_time` there instead of the old
  two-cursor `mark_processed()` unit test.
- security tests added for the ctx-based dispatcher rework (respect_acl
  enforcement, per-endpoint log sources).
