- fixed by-id requests on `fields` kind endpoints ignoring the endpoint
  `domain`: `GET`, `POST` and `DELETE` on
  `/kw_api/custom/<api_name>/<obj_id>` resolved the target with a bare
  `search([(model_id_field, '=', obj_id)])`. A record the domain
  excludes was therefore answered `200` with empty content on `GET`,
  written on `POST` and unlinked on `DELETE`, while a record the domain
  admits on purpose (an archived one, under a domain naming `active`)
  was refused. All three sites now resolve through the new private
  helper `_kw_resolve_by_id`, which combines the by-id condition with
  `get_own_domain()`; each caller keeps its own `400 data_error`
  "Wrong ID" refusal for an empty result. `function` and `code` kind
  endpoints are unchanged and still receive the raw id
- a `domain` that evaluates but cannot be turned into a query (an
  unknown field name, or a value that is not a list) no longer escapes
  as a `500 internal_error`: it is reported as `400 endpoint_error`
  "Endpoint domain is invalid", the same error `get_own_domain()`
  already raises for a domain it cannot evaluate, and the reason is
  logged as a warning beside it. A failure of the statement itself is
  not caught and still reaches the generic `500` handler, which rolls
  the transaction back and leaves Odoo's own retry in place
- `change` (`custom_endpoint_inbound.py`) resolves the target before it
  prepares and writes the payload, so a refused by-id `POST` no longer
  leaves a write behind
- a `DELETE` carrying no `<obj_id>` is refused with `400 data_error`
  "Wrong ID" instead of resolving `[(model_id_field, '=', False)]` and
  unlinking the first match, which on a char-keyed endpoint was any
  record with an empty key. The guard sits after the `kind == 'code'`
  branch and before the `kind == 'function'` branch: a code snippet
  receives `obj_id` and owns its own semantics, while a function
  endpoint no longer runs at all on a no-id `DELETE`
