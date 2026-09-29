- API key plaintext is now revealed through a transient wizard
  (kw.api.key.reveal) with a working copy button, shown once right after
  generation or regeneration. `create()` no longer auto-generates a key
  that was discarded unseen; the value is never stored in plaintext on
  kw.api.key, only its hash.
- api_key form: replaced the non-existent Odoo 18 widget
  `CopyClipboardText` with `CopyClipboardChar` so the copy button
  actually renders.
- handle_error: the responder is now picked once instead of duplicating
  the ctx/no-ctx return paths (7 returns collapsed to 4); behavior is
  unchanged.
