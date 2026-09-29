- run_as_user_id: technical user for unauthenticated requests, takes
  precedence over the legacy superuser fallback of respect_acl=False
- api key scoping: kw.api.key.custom_endpoint_ids restricts a key to
  the listed endpoints (empty = everywhere), 403 otherwise
- request_schema: optional JSON Schema subset validated against the
  body of create/update operations, invalid requests get 422
- endpoint kind "code": safe_eval(mode=exec) snippet executed with the
  api user env, result dict sets payload/status_code; snippet editing
  restricted to base.group_system
- route_path: custom URL paths served in addition to
  /kw_api/custom/<api_name>, registered on all workers without restart
  via routing cache invalidation; unique, blacklisted from /web, /odoo
  and /kw_api
