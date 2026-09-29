- performance: a paginated GET list on a `fields`-kind custom endpoint no
  longer materializes the full matching recordset to compute
  `totalElements` and slice out one page in Python. `CustomEndpoint.response`
  now asks `kw.api.alien.api_search` for exactly the requested page
  (`limit`/`offset` derived from `pageIndex`/`pageSize`) and
  `api_search_count` for the total count, so a request for 100 records out
  of 200k reads roughly 100 rows plus one `COUNT`, instead of 200k ids.
  `data_response` skips its own Python-level slice whenever the caller
  already supplied a DB-computed `total_elements`; the response shape
  (`content`, `code`, `totalElements`, `totalPages`, `numberOfElements`,
  `number`, `last`) is unchanged
  - models that implement the `kw_api_search` search hook keep the
    pre-existing behavior (full fetch via the hook, then a Python slice):
    the hook owns its own search semantics and is not guaranteed to honor
    `limit`/`offset`, so DB-side pagination is only used for the default
    domain-based search path
  - `totalElements` now comes from a separate `search_count` query run
    right after (not inside the same transaction snapshot guarantee as)
    the page query; under concurrent writes between the two queries,
    `totalElements` can therefore differ slightly from
    `numberOfElements * totalPages` (e.g. a record inserted or deleted
    between the count and the page fetch). This was already possible
    before this change whenever pages were fetched by separate HTTP
    requests; it is now also possible within a single request. Consumers
    that need a perfectly consistent total across concurrent writes should
    not rely on exact reconciliation between `totalElements` and the
    individual page contents
  - single-record GET, `function`-kind and `code`-kind endpoint responses
    are unaffected (unchanged Python-level pagination path)
