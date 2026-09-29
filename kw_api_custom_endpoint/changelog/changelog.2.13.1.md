- fixed the DB-side pagination regression introduced in `18.0.2.11.0`:
  a paginated list request (`GET /kw_api/custom/<api_name>`) carrying a
  `limit`/`offset`/`order`/`model_name`/`domain`/`user` query param
  crashed with a `500` (keyword-argument collision inside
  `kw.api.alien.api_search()`/`api_search_count()`, see `kw_api`'s
  `18.0.2.5.1` changelog for the full root cause and fix). These six
  names are now reserved and rejected with a clean `400` before the
  endpoint runs; use `pageSize`/`pageIndex` for pagination
- `?pageSize=0`, a negative `pageSize`, or a negative `pageIndex` on a
  paginated endpoint now return a `400` instead of a `500` (negative
  `pageSize`) or a silently-accepted empty page (`pageSize=0`)
- depends on `kw_api` `18.0.2.5.1`
