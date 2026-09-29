- rebuilt to match the ctx-based dispatcher rework of kw_api /
  kw_api_custom_endpoint (18.0.2.0.0): the `KwApi` class and the
  `kw_api_wrapper` decorator this module relied on are removed from
  kw_api, so spec generation now renders endpoint samples through
  `KwApiContext` instead.
- authentication documented in the generated spec keeps using the
  `Authorization` header (auth was already standardized on it before
  this rework); no change for API consumers here.
- first changelog entry for this module: no changelog directory
  existed before this version, so earlier 0.0.x history is not covered
  here.
