- performance: added `kw.api.alien.api_search_count(model_name, **kw)`,
  a count-only mirror of `api_search` that runs `search_count` instead of
  materializing the matching recordset; `api_search` now accepts explicit
  `limit`/`offset`/`order` arguments and passes them to `model.search()`,
  instead of always fetching every matching id. This is what lets a
  paginated GET on `kw_api_custom_endpoint` fetch only the requested page
  from the database (see the `kw_api_custom_endpoint` changelog for the
  wired-up behavior and the `totalElements` consistency note)
  - domain construction (string `domain` via `safe_eval`, the `update_date`
    -> `write_date` filter) is now shared between `api_search` and
    `api_search_count` through a private `_api_build_domain` helper, so the
    two can never drift out of sync
  - when paginating (`limit` or `offset` given) and the caller does not
    pass an explicit `order`, `api_search` now appends `id` to the model's
    default `_order` if it is not already part of it, guaranteeing a
    stable row order across pages; without this, models whose `_order` is
    not a unique key could return duplicate or missing rows across
    consecutive pages
  - `api_search_count` prefers a dedicated `kw_api_search_count` hook on
    the model; if only the legacy `kw_api_search` hook is defined, it
    falls back to `len(model.kw_api_search(**kw))` instead of returning
    the hook's recordset directly as a count (the recordset is not an
    `int` and previously would have produced a wrong `totalElements` if a
    caller naïvely mirrored `api_search`'s hook branch for counting);
    models that only implement the legacy hook still pay the full
    materialization cost for the count, same as they always have for the
    list itself
  - `api_search`/`api_search_count` now always pass `limit`, `offset` and
    `order` (possibly `None`) as explicit keyword arguments to the
    `kw_api_search` hook, in addition to the existing `**kw`; existing
    hooks that only declare `**kw` are unaffected
