- removed the `kw.api.key` `create` override, which wrote a fresh
  `secrets.token_urlsafe(120)` into `api_key` on every created key.
  `api_key` is the short preview field, so a created key carried a full
  plaintext key at rest in a field meant to hold only a preview, while
  `api_key_hash` stayed empty -- leaving a stored secret that no
  request could even authenticate with. A key now takes its value only
  from `_generate_api_key()` / `action_generate_api_key()`, which store
  the hash plus a four-dots-four preview and return the plaintext once.
  This restores parity with the `18.0` branch, which never had the
  override
- restored an assertion in `kw_api/tests/test_credential_hash.py`:
  `test_api_key_stores_hash_and_preview` asserted `assertTrue` on
  `api_key` after `create`, with the original `assertFalse` left
  commented out beside it. The assertion had been flipped to fit the
  override instead of the contract; it asserts `assertFalse` again, as
  it does on the `18.0` branch
- added migration `19.0.2.6.0/post-migration.py`, which clears
  `api_key` on the rows that carry no `api_key_hash`, the plaintext the
  removed override left behind. A row that has a hash keeps its preview
