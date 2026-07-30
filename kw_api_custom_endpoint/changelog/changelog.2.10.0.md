- security fixes:
  - `code_snippet` (Code-kind endpoints) and `eval_source` (Eval-kind
    endpoint fields) can no longer be set through `create()` by users
    who are not System administrators, closing an RPC bypass of the
    field-level `groups` restriction (Odoo only enforces field
    `groups` on `write()`, not on `create()`); `write()` is now also
    guarded explicitly for defense in depth
  - `respect_acl` and `run_as_user_id` are now restricted to System
    administrators, both at the view level (Security page) and at the
    ORM level (`create`/`write`); previously any kw_api Admin could
    disable ACL enforcement or force requests to run as an arbitrary
    user without holding System rights
  - `run_as_user_id` domain now excludes portal/public (share) users
    and the internal superuser (`base.user_root`)
  - `route_path` is now validated against a strict
    `^/[a-zA-Z0-9_-]+(?:/[a-zA-Z0-9_-]+)*$` pattern (no dynamic
    converters, no trailing/repeated slashes) and the forbidden-prefix
    list was extended (`/website`, `/my`, `/mail`, `/payment`,
    `/report`, `/jsonrpc`, `/xmlrpc`, `/websocket`, `/longpolling`,
    `/static`, `/base_static`); a single invalid `route_path` stored
    in the database (e.g. from before this fix) is now skipped with a
    log warning instead of breaking the routing map for the whole
    instance
  - the internal `kw_import_endpoints` method was renamed to
    `_kw_import_endpoints` (private, no longer RPC-callable); the
    import wizard and JSON import now silently drop `code_snippet`,
    `eval_source`, `run_as_login` and `respect_acl` from the imported
    payload (with a log warning) when the importing user is not a
    System administrator, instead of failing the import
  - `Export endpoints (JSON)` (`_kw_export_dict`) no longer leaks
    `code_snippet`, `eval_source`, the run-as user login or alert
    recipient logins to non-System administrators: these keys are now
    read without `sudo()` and entirely omitted from the exported JSON
    for users without the System group, instead of being exported as
    plain text/empty values readable by any user with read access to
    the endpoint (e.g. `kw_api.group_kw_api_user`); `_kw_import_endpoints`
    was updated to leave the corresponding fields untouched on update
    when a key is absent from the imported entry, instead of wiping
    them to empty/False
  - the attachment created by `action_export_json` is now linked to the
    exported endpoint record (`res_model`/`res_id`) instead of being an
    orphan attachment readable only by its creator
  - fixed a regression from the `respect_acl` field-level `groups`
    restriction above: `action_export_json`/`_kw_export_dict` used to
    raise `AccessError` for any non-System user because `respect_acl`
    was still read without `sudo()` as part of the plain export
    fields; scalar export fields (including `respect_acl`, which is a
    configuration flag, not a secret) are now read via `sudo()`, and
    so are the `model_id.model` / `model_field_id` /
    `relation_display_field_id` lookups used by the export (they need
    `ir.model`/`ir.model.fields` read access that ordinary users don't
    have); the export attachment is now created via `sudo()` too,
    since `ir.attachment` requires an internal user; write access to
    `respect_acl` (via `create`/`write`) remains restricted to System
    administrators as before
  - inbound relational payloads are no longer mass-assignable: when a
    relational endpoint field has no `data_endpoint` configured, only
    the configured match field is accepted in the nested payload and
    any extra key is rejected with a `422 validation_error`; previously
    every key sent by the client was passed straight to
    `write()`/`create()` on the co-model, bypassing the `is_changeable`
    whitelist (and running as superuser on endpoints with
    `respect_acl` disabled). The whitelist is now applied while
    building the values, so this covers the `find_update_or_create`,
    link and sync modes alike
  - database error details (constraint, table and column names, and the
    `DETAIL: Key (...)=(...)` row values) are no longer returned to API
    clients on `IntegrityError` or unexpected errors: the client gets a
    generic message and the full text goes to the server log only
  - `ir.model` / `ir.model.fields` metadata lookups performed by the
    import now use `sudo()`, so a kw_api Admin without the System group
    can actually import endpoints (previously the import raised
    `AccessError` before reaching the restricted-key drop logic
    described above, making that documented behavior unreachable);
    endpoint records themselves are still created and written as the
    current user, so ACL on `kw.api.custom.endpoint` still applies
- behavior change for existing installations: non-System
  administrators (including kw_api Admin without the "Settings /
  Technical Features" System group) lose the ability to edit
  `code_snippet`, `eval_source`, `respect_acl` and `run_as_user_id`
  from now on, both via the UI and via RPC; endpoints that already
  have these fields set keep working as before, only further edits
  by non-System users are blocked
