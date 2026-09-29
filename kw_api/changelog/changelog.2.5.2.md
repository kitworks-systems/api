- fixed a Postgres `bigint` overflow in `parse_pagination()`: `pageSize`/
  `pageIndex` only checked their lower bound (`>= 1`/`>= 0`), so a value
  beyond Postgres's `bigint` range (`2**63 - 1`, e.g. `?pageSize=2**63`
  or `?pageSize=10**30`) reached the ORM `search()` call as an invalid
  `LIMIT`/`OFFSET` and crashed with `psycopg2.errors
  .NumericValueOutOfRange` (HTTP 500) instead of a clean `400`
- also validates the *product* `pageIndex * pageSize` (the SQL `OFFSET`
  actually sent to the database, see `kw_api_custom_endpoint`'s
  `offset=ctx.page_index * ctx.page_size`): each factor can individually
  fit in `bigint` while their product still overflows it (e.g.
  `pageIndex=2**40` and `pageSize=2**40`); this case is rejected the
  same way
- this is a hard technical ceiling dictated by the Postgres `bigint`
  column type, not a product page-size cap: no upper bound below
  `2**63 - 1` is enforced, per the existing "no cap on pageSize" design
  decision
