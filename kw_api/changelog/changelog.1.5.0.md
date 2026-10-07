- Batch-safe create for kw.api.key and kw.api.token.
- Fix: with *One token per user* enabled, creating several tokens in one
  call no longer removes the tokens created by that same call.
