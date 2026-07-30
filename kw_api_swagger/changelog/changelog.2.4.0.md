- `/kw_api/swagger/` and `/kw_api/swagger/swagger.json` now require the
  `kw_api.group_kw_api_user` group (or any group implying it: manager,
  admin, system administrator). Previously both routes only checked
  `auth='user'`, so any logged-in user (including portal/share users)
  could browse the full API map - `api_name` values, models, fields and
  search parameters, plus the internal auth/attachment endpoints when
  `show_base_endpoints` is enabled - which amounted to a ready-made API
  reconnaissance guide for non-staff accounts.
- users without the group now get a 403 (`AccessError`) instead of the
  spec/UI.
