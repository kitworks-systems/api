- fixed one2many lines in a `POST` body deleting or unlinking records
  that do not belong to the record being written: a line
  `{"id": <id>, "_delete": true}` or `{"id": <id>, "_unlink": true}` was
  turned into a `(2, id)`/`(3, id)` command without checking the id, and
  Odoo applies these commands to any record of the comodel, so any line
  of any other record could be deleted (as superuser on endpoints with
  `respect_acl = False`), even with delete disabled on the endpoint
- `_delete` and `_unlink` now get the same check as an update by id: an
  id that is not one of the record's current lines answers
  `422 validation_error` "Related <model> id <id> is not part of this
  record"; on create, where the record has no lines yet, every such id
  is refused
- in nested one2many lines (a line inside a line) the ids are checked
  against the parent line when that line is given by `id`, so `_delete`,
  `_unlink` and an update by id work for its own lines, and ids of other
  lines are refused with the same `422`. If the parent line is found by
  the match field or is new, nested ids are refused. Nested `sync` still
  does not remove lines that are absent from the payload
- added tests for one2many line ownership (update, `_delete`, `_unlink`
  of a foreign line refused, own line deleted/unlinked) and for refusing
  sub-fields without a data endpoint
- an endpoint that runs requests as superuser (`respect_acl` disabled
  and no run-as user, e.g. endpoints migrated from 18.0.1.x) now logs a
  warning, once per database, endpoint and server process, asking to
  enable `respect_acl` or set a run-as user; behavior is unchanged
- **breaking:** an endpoint that runs with elevated rights (`respect_acl`
  disabled or a run-as user set) can now be changed or deleted only by
  System administrators, together with its field lines and their default
  many2many values. Before, an API admin could not change these two
  settings but could change everything else (model, kind, response
  function, fields, token requirement) and so use superuser rights on
  any model. An API admin who has to maintain such endpoints needs the
  System administrator role
- **breaking:** the same lock applies to an endpoint that is used as a
  data endpoint by an endpoint with elevated rights, directly or through
  other data endpoints: it is read with those rights, so an API admin
  could use them by changing its fields
- the restrictions for API admins also apply to values passed as
  `default_*` context keys on create: `default_endpoint_id` and
  `default_field_id` no longer add lines to a locked endpoint, and
  `default_respect_acl`, `default_run_as_user_id`,
  `default_code_snippet` and `default_eval_source` no longer set values
  only a System administrator may set
- JSON import by an API admin no longer fails as a whole because of an
  endpoint the API admin cannot change: that endpoint is left untouched
  and listed under "Skipped" with the reason, the rest is imported.
  `run_as_login` and `code_snippet` in the file (a System
  administrator's export always has them) no longer make the import fail
  for an API admin: they are ignored
- JSON import by an API admin accepts a real export file: `active` and
  the log settings (`is_log_enabled`, `log_retention_period`,
  `body_text_log_limit`, `type`, `alert_on_error`, `alert_min_code`,
  `rate_limit_per_minute`, `alert_logins`) are stored on the log source,
  which only a System administrator may change, so every such file failed
  with an access error. They are now ignored with a warning in the
  server log: an existing endpoint keeps its values, a new one gets the
  defaults. A new endpoint with `"active": false` is not created but
  listed under "Skipped", so that it does not become active
- JSON import by an API admin no longer erases eval expressions: an update
  recreates the field lines, and an API admin can neither export nor
  write `eval_source`, so eval fields would be left with an empty
  expression. An existing endpoint with an eval expression in any field is
  now left untouched and listed under "Skipped"
- JSON import in the "Update existing by API name" mode finds archived
  endpoints too and updates them; before, it tried to create a second
  endpoint with the same `api_name` and failed on the unique constraint.
  `active` in the file decides whether the endpoint is restored; without
  it, or for an API admin, the endpoint stays archived
- **breaking:** a `function` endpoint refuses a private response function
  (a name starting with `_`), as Odoo RPC does: saving it raises a
  validation error, and an endpoint saved with such a name earlier
  answers `400 endpoint_error` "Wrong Settings" and logs a warning
- custom endpoints use the `kw_api` 2.6.0 log rules: the per-ip rate
  limit runs before the API key and token checks (also for an unknown
  `api_name`, which used to answer `404` without any limit), and the
  request body is logged only once the request passed authentication
- an `api_name` with a NUL character in the URL (`/kw_api/custom/%00`) is
  handled as any other unknown name: `404`, a log row and the per-ip rate
  limit. Before, it answered `500` with a traceback in the server log,
  without a log row and without any limit
