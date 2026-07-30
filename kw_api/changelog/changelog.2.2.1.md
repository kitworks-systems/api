- fixed a registry-load warning: `_sql_constraints` messages and
  Selection labels wrapped in `_()` were evaluated at import time, where
  no language context exists, emitting "no translation language
  detected, skipping translation" on every registry load. Plain strings
  are used instead; Odoo still exports selection labels and constraint
  messages for translation.
