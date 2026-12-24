- **breaking:** attachment routes (`GET /kw_api/attachment/<id>`,
  `/kw_api/image/...`, `POST /kw_api/attachment`) now require an API key
  by default; before, they were anonymous unless
  `kw_api.kw_api_key_attachment_required` was enabled, so anyone could
  read every attachment by enumerating ids and upload files as superuser
- replaced the "Api-Key Attachment Required" setting with an opt-in
  "Public attachment access" (`kw_api.kw_api_attachment_public`, off by
  default); it opens only the read routes, uploads always require an
  API key
- migration removes the old `kw_api.kw_api_key_attachment_required`
  parameter and logs a warning on databases where attachments were
  public; integrations that read attachments without a key must send
  one or enable "Public attachment access"; integrations that upload
  without a key must send one
- request logs now mask the `Cookie` header like `Authorization`,
  `access_token` and `api_key`: a request carrying an Odoo session
  cookie no longer stores `session_id` in clear text in the log
- **breaking:** portal and public users (`share=True`) no longer get API
  tokens: `POST /kw_api/auth/token` answers `auth_error` "Wrong login /
  password" for them (the reason is logged), their refresh tokens are
  refused, and a token that already exists for such a user is no longer
  accepted. On custom endpoints that still run as superuser, a token of
  any portal user used to grant superuser access
- API tokens no longer outlive the user: a token of an archived user is
  no longer accepted and its refresh token is refused (before, an
  archived user kept API access forever by refreshing the token);
  archiving a user or changing the password now revokes all API tokens
  of the user, so the integration has to request a new token
- the per-ip rate limit (`rate_limit_per_minute` of the log source) now
  runs before the token and API key checks: requests without valid
  credentials used to be rejected with `401` before the limit was
  checked, so they were never limited; over the limit they now get `429`
- the per-key rate limit (`rate_limit_per_minute` of the API key) now
  works on the attachment routes too: they check the key later than
  other routes, so only the per-ip limit was applied to them. With
  "Public attachment access" enabled the read routes do not check the
  key, so its limit does not apply to them
- the request body is no longer logged for a request that does not pass
  the rate limit and authentication checks: the log row is still created
  (URL, method, masked headers, ip), but `request_body` keeps the
  placeholder `<not stored: the body is kept only for a completed
  request that passed the access checks>`; the body is written when the
  request finishes, only if it passed the checks (or the route requires
  none). On the attachment routes it is stored only after the API key
  check, or for a public read. Before, any anonymous client could store
  up to `body_text_log_limit` KB per request in the log
- NUL characters in the request body (e.g. a binary file sent to
  `POST /kw_api/attachment`), the response body or the error text no
  longer break the API log. Before, PostgreSQL refused such values: with
  a NUL in the request body the log row was not created at all, and with
  a NUL in the response body or the error text the final update of the
  row was refused, so the response code, response body, error and process
  time were lost. NUL characters are now removed from the logged copies;
  the endpoint still gets the request body unchanged, and the client the
  response
- new `KwApiContext.begin_log()` and `allow_log_body()`, and a new
  routing flag `kw_defer_log_body`, for controllers that check
  credentials themselves
- a database integrity error (unique or foreign key constraint, not null
  column) on a `kw_api` route no longer returns the PostgreSQL error text
  to the client: it answered `400` with the raw message, which names the
  constraint, the columns and the conflicting value of another record;
  it now answers `400` "Data integrity error" and the details go to the
  server log (and to the API log, as before, when the error is handled
  there). The same answer is given when the error occurs while Odoo
  saves the remaining changes after the endpoint has returned: Odoo
  turns it into a `ValidationError` with the database details, which
  used to be sent to the client. Validation and user errors raised by an
  endpoint itself are returned as before
- API tokens are now generated from at least 32 random bytes: the "Token
  length" setting (`kw_api.kw_api_token_length`, random bytes, default
  40) accepted any value, and since the token is a sha256 of these bytes
  a length of 1 gave only 256 possible tokens. A smaller value already
  stored is raised to 32 with a warning in the log, a non-numeric one
  falls back to the default instead of failing the token request with
  `500`, and the setting refuses values below 32. The migration raises a
  stored smaller value to 32, so saving the Settings is not refused; a
  non-numeric value is left as is with a warning in the log
- documented that the API key IP allowlist, the per-ip rate limit and
  the logged ip need Odoo `proxy_mode` behind a reverse proxy (README
  section "Behind a reverse proxy" and field help), and that Odoo
  ignores `proxy_mode` when the proxy does not send `X-Forwarded-Host`;
  without them every request comes from the proxy address, so an
  allowlist with the proxy address accepts any client and all clients
  share one rate limit. Behavior is unchanged
- documented that "Public attachment access" lets anyone read every
  attachment by enumerating ids, and that any valid API key reads all
  attachments of the database
