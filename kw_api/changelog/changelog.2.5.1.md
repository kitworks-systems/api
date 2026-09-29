- fixed the DB-side pagination regression introduced in `18.0.2.3.0`:
  `kw.api.custom.endpoint.response()` forwarded raw client query params
  next to the explicit `limit`/`offset`/`order`/`model_name`/`domain`/
  `user` keyword arguments of `kw.api.alien.api_search()` /
  `api_search_count()`, so a client-supplied `?limit=`/`?offset=`/
  `?order=`/`?model_name=`/`?domain=`/`?user=` query param raised
  `TypeError: got multiple values for keyword argument` -> HTTP 500.
  These six names are now reserved query params, rejected with a clean
  `400` naming the offending param and pointing to `pageSize`/
  `pageIndex` for pagination, enforced once at the dispatcher entry
  point for every kw_api route (`reject_reserved_query_params()`,
  `kw_api/core/context.py`)
- `parse_pagination()` now rejects out-of-range `pageIndex`/`pageSize`
  with a `400` instead of letting them reach the ORM search: negative
  `pageIndex`, and `pageSize <= 0`, previously produced an invalid SQL
  `LIMIT`/`OFFSET` (HTTP 500) or a silently-accepted empty page; no
  upper bound is enforced on `pageSize`
- `KwApiDispatcher.handle_error()`'s catch-all branch now rolls back
  the request cursor before building the error response: an unrelated
  internal DB-level failure (not `IntegrityError`, not one of the
  Odoo access/user-error classes) left the cursor in an aborted
  transaction, so building the structured JSON error body and logging
  the request via `kw_http_request_log` themselves raised a second,
  unhandled `InFailedSqlTransaction`, defeating the catch-all and
  leaking a raw Odoo traceback instead of a `500 internal_error` JSON
  body. The HTTP status for a genuine internal failure is unchanged
  (still `500`); only the response body format and its robustness are
  fixed
