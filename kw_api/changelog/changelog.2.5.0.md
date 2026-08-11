- fixed `kw.api.token.default_get`: it read
  `kw_api.kw_api_token_expire_hours` / `kw_api_refresh_token_expire_hours`
  via `ir.config_parameter.get_param()` without a fallback default, so
  `int(False)` evaluated to `0` whenever the parameter was unset and any
  token created through the backend form (Settings/Technical UI) was
  born already expired. `update_token()` already used `24`/`720` as
  fallback defaults; `default_get()` now uses the same values, extracted
  into `DEFAULT_TOKEN_EXPIRE_HOURS`/`DEFAULT_REFRESH_TOKEN_EXPIRE_HOURS`
  in `kw_api/models/api_token.py` so the two call sites cannot drift
  apart again.
- expanded the "Migration from 18.0.1.x" section of the README with the
  parts that block a straight port of client modules: the JSON-RPC
  envelope removal for former `type='json'` endpoints, the `kw_cors`
  vs `kw_cors_headers` CORS/OPTIONS mechanics, the `website`/
  `request.session` hard blocker for cart-style endpoints, the
  `auth` default change from `public` to `none`, `ctx.response.
  paginated()` requiring a recordset and a `serializer=`, an
  exception-to-HTTP-status table, the helpers that did not change, three
  silent semantic changes that return `200 OK` with different data
  instead of an error, and a pre-`-u` checklist; also corrected the
  "Wire compatibility (kept)" bullet, which incorrectly claimed JSON
  response shapes were unchanged for every endpoint
