- security fixes:
  - `kw.api.key.reveal` no longer persists the plaintext API key in the
    database: the wizard is now an `AbstractModel` (no table at all), the
    plaintext key is passed through the reveal action's `context`
    (`default_key_plain`) and only ever exists in memory for the duration
    of the request/response; previously it sat in the `kw_api_key_reveal`
    transient table (and therefore in DB backups) until the daily
    autovacuum cron ran; the reveal form text was also corrected to match
    actual behavior
  - installations that were already on an intermediate `18.0.2.2.x`
    version (where `kw.api.key.reveal` was still a `TransientModel`) get
    their leftover `kw_api_key_reveal` table, with its stored plaintext
    keys, dropped by migration; a fresh install from `18.0` never created
    this table, so the migration is a safe no-op there
  - `/kw_api/auth/token` now goes through the same login-failure cooldown
    as the standard Odoo login (`res.users._assert_can_auth`,
    `base.login_cooldown_after` / `base.login_cooldown_duration`) for
    both existing and non-existing logins, closing a brute-force gap
    where cooldown tracking was only triggered once a matching user was
    found
  - the "unknown login" response no longer skips password hashing: a
    dummy `passlib` verification is performed even when the login does
    not exist, removing the timing side-channel that allowed enumerating
    valid logins by response time; the uniform `auth_error` message and
    status code are unchanged; the dummy verification call previously
    raised `AttributeError` (odoo core's `CryptContext` wrapper does not
    proxy passlib's `dummy_verify`) which was silently swallowed by the
    generic error handler, so the dummy hash was never actually computed
    and the timing side-channel stayed open; this is now fixed by reaching
    into the wrapper's private `__obj__` (the real passlib context) at the
    single call site instead of monkeypatching odoo core's `CryptContext`
    class - an earlier version of this fix patched the class globally,
    which was reverted because it silently changes the behavior of the
    whole process for every addon, not just this controller; the call
    falls back to the context itself when `__obj__` is absent (e.g. under
    odoo's own test harness, which returns a raw passlib context)
  - authentication errors other than `AccessDenied` (e.g. the
    `AttributeError` above) are now logged with a warning instead of
    being silently converted to the same `auth_error` response, so
    similar defects are visible in the logs going forward
  - `kw.http.request.log.source` (`log_source_api`) now ships with a
    non-zero default `rate_limit_per_minute` (60) so brute-force/flood
    protection on the auth endpoint is active out of the box instead of
    requiring manual configuration; existing installations get this
    default applied by migration only if the field was still at its
    previous default (0)
  - request/response bodies logged via `kw.http.request.log` are now
    truncated to the log source's `body_text_log_limit` (in KB) before
    they ever reach the database, including for requests logged before
    authentication is verified (e.g. custom endpoint dispatch); this
    caps the amount of data an anonymous client can force into the log
    table/DB backups by flooding endpoints with large bodies
  - error alert emails (`kw.http.request.log.source.alert_on_error`) are
    now throttled per source via the new `alert_throttle_minutes` field
    (default 15 minutes, 0 disables throttling): at most one alert email
    is sent per throttle window per source, instead of one email per
    logged error, preventing outbound mail flooding when a source is
    being hammered with error responses
