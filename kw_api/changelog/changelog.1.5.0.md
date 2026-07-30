- Internal credential storage hardening: API tokens, refresh tokens and API
  keys are now stored as digests; values presented by clients are matched by
  digest, so existing integrations keep working without any change
- API key value is shown once on regeneration; list and form views display
  a short preview instead of the full value
- Existing records are converted in place during module update
- Fixed token issuing for users without Settings access rights:
  login log record is now created with elevated rights, as Odoo core does
