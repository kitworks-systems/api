- fixed `KwApiDispatcher` returning `HTTP 500` instead of the correct
  `401`/`400`/`429` on every early-error path (`require_token`,
  `require_api_key`, `enforce_rate_limit`, `parse_body`, `parse_pagination`):
  `request.params` was only assigned in `dispatch()`, after the
  `_early_error` early-return, so it never existed on the error path;
  `ir.http._post_dispatch` (overridden by the `utm` module, installed by
  default) unconditionally reads `request.params` and raised
  `AttributeError`, which the framework turned into a generic `500`
- `request.params` is now assigned in `pre_dispatch()`, right after
  `super().pre_dispatch()` and before any early-error can occur, so it is
  always present regardless of how the request is rejected
- guarded the params build against `get_http_params()` failures: on any
  exception it falls back to `dict(args)` instead of leaving
  `request.params` unset
- fixed a body-size gate regression from the fix above: the cheap
  `request.params = dict(args)` assignment now runs unconditionally in
  `pre_dispatch()` without touching the request body; the expensive
  `get_http_params()`/form parsing (which buffers the body) moved to
  `dispatch()`, reached only on the normal (non-early-error) path
- added `KwApiContext.check_content_length()`, run first in
  `pre_dispatch()`, which rejects a request whose declared
  `Content-Length` exceeds `max_content_length` with a `413` before any
  of `build_log_vals()`/`parse_body()`/`get_http_params()` reads the body
  into memory, closing the buffer-before-reject window on routes such as
  `POST /kw_api/attachment`
- narrowed the catch-all around the deferred params build in
  `dispatch()` to `werkzeug.exceptions.HTTPException` so unexpected
  parsing bugs are no longer silently swallowed and instead reach the
  standard `handle_error()` path
