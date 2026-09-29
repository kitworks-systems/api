- static framework endpoints (auth token issue/refresh/revoke,
  attachment upload/get) can now be advertised in the generated OpenAPI
  spec; controlled by the `kw_api_swagger.show_base_endpoints`
  ir.config_parameter (boolean, parsed with str2bool). Hidden by
  default, preserving the earlier security decision to keep them out
  of the public docs while the routes themselves keep working.
