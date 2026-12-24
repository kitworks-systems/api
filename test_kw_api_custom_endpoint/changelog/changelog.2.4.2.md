- coverage for the JSON import run by an API admin who is not a System
  administrator (test_export_import.py):
  - endpoints locked for System administrators (privileged ones and
    their data endpoints, archived ones included) are skipped with a
    reason and left unchanged, the rest of the file is imported
  - `code_snippet` and `run_as_login` from the file are ignored and the
    stored snippet is kept, also when the file has none; an unmodified
    export made by a System administrator is accepted
  - log settings, `active` and `alert_logins` from the file are ignored
    with one warning per entry on update; a new endpoint gets the
    default log settings, a new inactive endpoint is skipped
  - an endpoint with eval expressions is skipped, so its expressions are
    not erased; `eval_source` from the file is not written
- coverage for the JSON import run by a System administrator: log
  settings, `active`, alert users and eval expressions are written
  (test_export_import.py).
- coverage for archived endpoints: the import updates an archived
  endpoint instead of creating a second one, only a System administrator
  can unarchive it this way, and the create-only mode refuses its
  `api_name` (test_export_import.py).
