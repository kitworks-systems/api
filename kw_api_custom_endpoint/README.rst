Kitworks Custom Endpoint
=========================================================================

Declarative REST endpoints for the Kitworks API framework (``kw_api``).
A System or kw_api administrator configures an endpoint entirely from
the Odoo UI - model, exposed fields, allowed operations, security and
logging - and the module serves it over the ``kw_api`` dispatcher
(token/api-key auth, JSON/XML responses, pagination, per-request
logging) documented in ``kw_api/README.rst``, without writing a
controller.

Endpoint kinds
-------------------------------------------------------------------------

Each ``kw.api.custom.endpoint`` has a ``kind``:

- ``fields`` (default) - standard list/get/create/update/delete over
  ``model_id``, driven by ``field_ids`` (outbound/inbound field
  mapping), an optional base ``domain`` (safe-eval'd and AND-ed with
  any client search filters, and with the id lookup too: GET, POST and
  DELETE on an id the domain does not admit answer ``400 data_error``
  / "Wrong ID", and a ``domain`` that cannot be evaluated or turned
  into a query answers ``400 endpoint_error`` / "Endpoint domain is
  invalid") and ``model_id_field`` (the field used to look records up
  by the URL id, ``id`` by default; only ``integer`` or ``char``
  fields are accepted).
- ``function`` - every verb (GET list/get, POST create/update, DELETE)
  is forwarded to a single Python method named in
  ``response_function``, called on ``model_id`` as the resolved API
  user with ``obj_id``, ``param_data=ctx.data``, ``request_method``
  and any query-string kwargs. Its return value is wrapped the same
  way as a ``fields``-kind response (a returned recordset is paginated
  and rendered through ``field_ids``, anything else is wrapped as
  ``{'content': ..., 'code': '200'}``). Request-schema validation is
  not applied on this kind.
- ``code`` - a ``code_snippet`` is executed with ``safe_eval`` (exec
  mode) for GET/POST/DELETE alike. Available names: ``env``,
  ``model``, ``endpoint``, ``ctx``, ``data`` (``ctx.data``), ``params``
  (the call kwargs), ``obj_id``, ``request_method``, ``json``,
  ``time``, ``datetime``, ``dateutil``, ``pytz``, ``KwApiError``,
  ``UserError``. The snippet must assign a dict to ``result``:
  ``{"payload": ..., "status_code": 200}`` (``status_code`` defaults
  to 200). A raised ``KwApiError`` propagates as-is, and so does a
  PostgreSQL serialization failure, lock not available or deadlock,
  which Odoo's request retry reruns; any other exception is reported
  as ``endpoint_error`` / "Wrong Settings".
  POST additionally runs ``request_schema`` validation before the
  snippet.

``code_snippet`` is restricted to ``base.group_system`` (view group and
ORM-level guard on both ``create()`` and ``write()``): it lets whoever
edits it run arbitrary Python against ``env`` with the rights the
endpoint resolves to (see Security below), so only System
administrators - not every kw_api administrator - can set or change
it.

Operations and flags
-------------------------------------------------------------------------

- ``is_list_enabled`` / ``is_get_enabled`` / ``is_create_enabled`` /
  ``is_update_enabled`` / ``is_delete_enabled`` gate, respectively,
  GET without an id, GET with an id, POST without an id, POST with an
  id and DELETE; a disabled operation returns ``403 forbidden``
  before the endpoint logic runs. List and get default to enabled,
  create/update/delete default to disabled.
- DELETE always addresses one record: without an id it is refused with
  ``400 data_error`` / "Wrong ID" on ``fields`` and ``function`` kind
  endpoints, so no ``response_function`` runs either. A ``code``
  endpoint still gets its snippet executed with an empty ``obj_id``
  and decides for itself.
- ``is_paginated`` (default enabled) wraps list responses in the
  pagination envelope described below. When disabled, the response is
  ``{'content': ..., 'code': '200'}``; if the (unpaginated) result set
  happens to contain exactly one record, ``content`` is that single
  record's object rather than a one-element array.
- ``is_token_required`` / ``is_api_key_required`` (both default
  enabled) require, respectively, a valid ``kw_api`` bearer token and
  a valid API key for the request.
- ``is_json_required`` (default enabled) controls whether the request
  body is parsed as JSON into ``ctx.data``; when disabled the body is
  left unparsed and the endpoint (typically a ``code`` snippet) is
  responsible for reading it.
- ``is_cors_required`` (default disabled, not shown on the form; set it
  through JSON import) enables CORS: with it set,
  an ``OPTIONS`` preflight returns ``204`` with CORS headers and
  responses carry CORS headers; without it, ``OPTIONS`` returns
  ``405``.
- ``type`` (``json`` or ``xml``, delegated from the log source, see
  Logging below) selects the response serialization; any other stored
  value falls back to JSON.
- ``request_schema`` is an optional JSON Schema subset (``type``,
  ``required``, ``properties``, ``items``, ``enum``) validated against
  the request body of create/update calls on ``fields`` and ``code``
  kind endpoints; a violation returns ``422``.

Custom route paths
-------------------------------------------------------------------------

An endpoint is always reachable at
``/kw_api/custom/<api_name>``. ``route_path`` additionally serves it
(and ``route_path/<obj_id>``) at a custom path.

- The path must start with ``/`` and every ``/``-separated segment may
  only contain letters, digits, ``_`` and ``-`` - no dynamic
  converters, no trailing or repeated slashes. An invalid value is
  rejected by a model constraint.
- It must not start with (or be) one of the reserved prefixes:
  ``/web``, ``/odoo``, ``/kw_api``, ``/website``, ``/my``, ``/mail``,
  ``/payment``, ``/report``, ``/jsonrpc``, ``/xmlrpc``,
  ``/websocket``, ``/longpolling``, ``/static``, ``/base_static``.
- ``route_path`` is unique across endpoints (SQL constraint).
- Custom routes are generated on the fly from the active endpoints
  that have a ``route_path`` set (``ir.http._generate_routing_rules``)
  and take effect on every worker without a restart: creating,
  renaming or toggling the ``active``/``api_name`` of a routed
  endpoint invalidates the registry's routing cache. A ``route_path``
  already stored in the database that fails the routing-map
  validation (e.g. a leftover invalid value) is skipped with a log
  warning instead of breaking routing for the whole instance.

Endpoint fields
-------------------------------------------------------------------------

Each ``kw.api.custom.endpoint.field`` wraps one ``model_field_id``
(``kind='field'``, the default) or an arbitrary Python expression
(``kind='eval'``).

- ``outbound_api_name`` / ``outbound_name`` is the key used for the
  field in outbound (read) JSON; empty falls back to the technical
  field name.
- ``inbound_api_name`` / ``inbound_name`` is the key accepted for the
  field in the inbound (write) payload; only fields with
  ``is_changeable`` enabled are considered when building the create/
  update mapping.
- ``is_changeable`` (default enabled) - whether the field takes part
  in create/update payload mapping at all.
- ``is_searchable`` (default disabled) - exposes the field as an
  allowed query-string filter on a ``fields``-kind list endpoint,
  under its ``outbound_name``, optionally suffixed with
  ``__<operator>``: ``eq``, ``not_eq``, ``gt``, ``gte``, ``lt``,
  ``lte``, ``like``, ``ilike``, ``not_like``, ``not_ilike``,
  ``empty``, ``not_empty``. Without a suffix, text-type fields
  (``char``/``selection``/``text``/``html``) default to ``ilike``,
  everything else to an exact match. For a many2one/many2many/
  one2many field, only the bare id is searchable unless the field has
  a ``data_endpoint_id``: then that data endpoint's own searchable
  fields become allowed one level deep as
  ``outbound_name__sub_outbound_name``. Any query key that isn't
  configured this way is silently ignored rather than injected into
  the ORM domain.
- ``relation_display`` controls how a many2one/many2many/one2many
  value is rendered outbound: ``pure_id`` (bare id/ids), ``id_only``,
  ``id_name``, ``id_date``, ``id_name_date``, ``single_field`` (the
  value of ``relation_display_field_id`` - direct for many2one, a
  list for x2many), or ``data_endpoint`` (default: the full nested
  payload built from the target endpoint's own ``field_ids``).
- ``data_endpoint_id`` is the ``kw.api.custom.endpoint`` (restricted
  to endpoints on the field's comodel) used to render the relation
  outbound and, for most inbound modes below, to resolve/create
  related records.
- ``kind='eval'`` fields evaluate ``eval_source`` (a Python expression,
  not exec) per record with ``env``, ``model``, ``record``, ``time``,
  ``datetime``, ``dateutil``, ``pytz``, ``json``, ``float_compare``,
  ``round``, ``is_zero`` and ``html2text`` in scope. Like
  ``code_snippet``, ``eval_source`` is restricted to
  ``base.group_system`` on both the view and the ORM (``create()`` and
  ``write()``), since it is arbitrary Python evaluated with database
  access.

Inbound relations
-------------------------------------------------------------------------

Relational fields (many2one/many2many/one2many) in a create/update
payload on a ``fields``-kind endpoint are resolved according to the
field's ``inbound_relation_mode``:

- ``link_update`` (default) - "Link / Update": links existing records
  (many2many replace, one2many add/update).
- ``link`` - "Link only": never creates a related record.
- ``create`` - "Create": allows inline creation of related records.
- ``find_or_create`` - matches by ``match_field``, then links the
  match or creates a new record.
- ``find_update_or_create`` - matches by ``match_field``, then updates
  the matched record with the payload (or creates it if no match).
- ``sync`` - like the "or create" modes, and for one2many also removes
  existing lines that are absent from the payload (hard-deleted if the
  inverse field is required, unlinked otherwise).

``match_field`` is the comodel field used for matching; if left empty
it defaults to the linked data endpoint's ``model_id_field``, or
``id`` if there is none.

Without a ``data_endpoint_id`` configured on the relational field, a
nested object in the payload may only contain the match field (plus
the control keys ``id``, ``_delete``, ``_unlink``) - any other key is
rejected with ``422 validation_error``. Passing the related id(s)
directly as an integer or a list of integers is always accepted and
bypasses this restriction, since no field mapping is involved.
One2many lines also support ``{"id": ..., "_delete": true}`` (hard
delete) and ``{"id": ..., "_unlink": true}`` (detach only). A line id
must belong to the record being written or, for lines nested in another
line, to that parent line, which must itself be given by ``id``;
otherwise the request is rejected with ``422``. ``sync`` never removes
absent lines of a nested one2many. Nested
relation payloads are capped at 5 levels of depth; a deeper payload is
rejected with ``422``. Inline creation of a related record still
enforces the comodel's required fields.

Inbound binary fields
-------------------------------------------------------------------------

A ``binary``-typed field in the create/update payload of a
``fields``-kind endpoint accepts:

- a ``data:`` URI with an explicit ``;base64`` marker
  (``data:<mediatype>;base64,<payload>``): the prefix up to and
  including the comma is stripped and only the base64 payload is kept;
- a ``data:`` URI without a ``;base64`` marker: left untouched, same
  as any other opaque string;
- a plain base64 string with no ``data:`` prefix: left untouched, so
  existing clients that already send raw base64 keep working;
- an ``http://`` or ``https://`` string: rejected with ``422
  validation_error`` - fetching binary content from a client-supplied
  URL on the server is a SSRF vector and is intentionally not
  implemented;
- any non-string value (``False``, ``None``, raw bytes): passed
  through unchanged.

Security
-------------------------------------------------------------------------

- ``respect_acl`` (default enabled, ``base.group_system``): when
  enabled and the request resolved an authenticated user, the request
  runs with that user's rights. Otherwise, if ``run_as_user_id`` is
  set, the request runs as that user. Otherwise, a disabled
  ``respect_acl`` falls back to the superuser (legacy behaviour);
  with ``respect_acl`` enabled and no authenticated user, the request
  runs as the public user. ``run_as_user_id`` therefore takes
  precedence over the legacy superuser fallback, but never overrides
  an authenticated user while ``respect_acl`` is on. This applies to
  ``fields``, ``function`` and ``code`` kind endpoints alike.
- ``run_as_user_id`` (``base.group_system``) excludes portal/public
  (share) users and the internal superuser (``base.user_root``) from
  its domain.
- Both fields are restricted to System administrators - in the
  Security tab of the form (``groups="base.group_system"``) and at
  the ORM level on ``create()``/``write()`` of the endpoint, so the
  restriction also holds over RPC and import. Since
  ``base.group_system`` implies ``kw_api.group_kw_api_admin`` but not
  the other way round, a kw_api administrator who is not also a
  System administrator can manage everything else on an endpoint
  (model, fields, routes, flags) but cannot see or change
  ``code_snippet``, ``eval_source``, ``respect_acl`` or
  ``run_as_user_id`` - those keep whatever value a System
  administrator last left them at.
- An endpoint that runs with elevated rights (``respect_acl`` disabled
  or ``run_as_user_id`` set), or is used by such an endpoint as a data
  endpoint (directly or through other data endpoints), can be changed or
  deleted, together with its fields, only by a System administrator: a
  data endpoint is read with the rights of the endpoint that uses it.
- API key scoping: ``kw.api.key.custom_endpoint_ids`` restricts a key
  to the listed endpoints; empty means the key is accepted on every
  endpoint. A key scoped to other endpoints is rejected with ``403
  forbidden`` on this one.
- Rate limiting: both the endpoint's own log source
  (``rate_limit_per_minute``, keyed by client IP) and the resolved API
  key (``kw.api.key.rate_limit_per_minute``, keyed by login) are
  enforced before the request runs, each returning ``429`` with
  ``Retry-After`` when exceeded; either limit is enforced only while
  logging is enabled for that source/key. The API key limit is not
  applied to requests that also resolve a token user.

Pagination
-------------------------------------------------------------------------

List requests read ``pageIndex`` (0-based, default 0) and ``pageSize``
(default 100) from the query string. A paginated response is::

    {
        "content": [...],
        "code": "200",
        "totalElements": <int>,
        "totalPages": <int>,
        "numberOfElements": <int>,
        "number": <pageIndex>,
        "last": <bool>
    }

For a ``fields``-kind list (and no ``kw_api_search`` hook on the
model), the requested page is fetched directly from the database with
``limit``/``offset`` derived from ``pageIndex``/``pageSize``, and
``totalElements`` comes from a separate count query, instead of
loading the whole matching set into Python and slicing it. Ordering is
made stable by appending ``id`` to the model's ``_order`` when it
isn't already part of it, so paging is deterministic across requests.
Because the count query runs separately from the page query,
``totalElements`` can differ slightly from ``numberOfElements *
totalPages`` under concurrent writes between the two. Models that
implement a ``kw_api_search`` hook keep the previous full-fetch-then-
slice behaviour, since the hook is not guaranteed to honor
``limit``/``offset``. Single-record GET, and ``function``/``code``
kind responses, are unaffected by the database-side pagination and
still use the Python-level path.

Logging and alerts
-------------------------------------------------------------------------

Each endpoint (via ``kw.http.request.log.source.mixin``) owns its own
``kw.http.request.log.source``, auto-created with a random-suffixed
name when the endpoint is created. Every request to the endpoint -
including unauthorized/forbidden responses - is logged against that
source into the shared ``kw.http.request.log`` model. A ``404`` for an
unknown ``api_name`` is logged against the ``kw_api`` source.

- ``is_log_enabled`` (default enabled) toggles logging for this
  endpoint.
- ``log_retention_period`` (days, ``0`` stores no logs at all, which
  also stops rate limiting and error alerts) drives the log cleanup cron.
- ``body_text_log_limit`` (Kb, default 100) - bodies larger than this
  are stored as an attachment instead of inline text.
- ``alert_on_error`` sends an email to ``alert_user_ids`` when a
  logged response code is at or above ``alert_min_code`` (default
  500); ``alert_throttle_minutes`` (default 15) limits how often an
  alert email is resent for the same source, ``0`` disables
  throttling.

The "Logs" smart button on the endpoint form opens
``kw.http.request.log`` filtered on this endpoint's log source.

Export and import
-------------------------------------------------------------------------

"Export JSON" (form button, ``action_export_json``) writes a JSON
array of the selected endpoints as a downloadable attachment, meant
for moving endpoint configuration between databases. References are
resolved by name rather than internal id: the model by its technical
name, endpoint fields by field name, a field's ``data_endpoint`` by
the target endpoint's ``api_name``, and the run-as/alert users by
login. The per-endpoint log source is never carried over - a fresh one
is (re)generated on import regardless of mode.

For an exporting user who is **not** a System administrator,
``code_snippet``, the run-as login, the alert recipients' logins
(top-level) and each field's ``eval_source`` are entirely **absent**
from the export - not blanked out, simply not present as keys - since
they are read without ``sudo()``.

The Import wizard (``kw.api.custom.endpoint.import.wizard``) accepts a
JSON file (a single object or an array) and a mode:

- ``upsert`` - updates the existing endpoint matched by ``api_name``,
  or creates a new one if none matches. An archived endpoint is matched
  too; ``active`` in the entry decides whether it is restored, and
  without that key it stays archived;
- ``create`` - always creates a new endpoint. If an endpoint with the
  same ``api_name`` already exists, the wizard does not detect the
  collision beforehand; the subsequent ``create()`` fails on the
  ``api_name_uniq`` constraint.

For the restricted endpoint keys (``code_snippet``, ``run_as_login``),
an entry that omits the key entirely leaves the existing value untouched
on update; an entry that includes the key is imported as-is only when the
importing user is a System administrator, and otherwise the key is not
written (with a server log warning if it has a value) rather than failing
the whole import.

``eval_source`` belongs to a field, and an update deletes the endpoint's
fields and recreates them from the entry, so the stored expressions are
never kept:

- for a System administrator, the expressions come from the entry; a
  field whose entry has no ``eval_source`` ends up with an empty
  expression. This is the case for a file exported by a user who is not a
  System administrator;
- for any other importer, an existing endpoint (active or archived) with
  an expression in any of its fields is left untouched and listed under
  "Skipped". On other endpoints, ``eval_source`` from the entry is dropped
  with a server log warning and the field is created with an empty
  expression.

An existing endpoint the importer may not change (see `Security`_) is
left untouched and listed in the wizard result under "Skipped".
``respect_acl`` behaves differently: for a non-System
importer it is excluded from the write in every case, whether or not
the entry contains it, so it is never modified by an import unless the
importer holds System rights.

``active`` and the log settings (``is_log_enabled``,
``log_retention_period``, ``body_text_log_limit``, ``type``,
``alert_on_error``, ``alert_min_code``, ``rate_limit_per_minute``,
``alert_logins``) are written to the log source of the endpoint, which
only a System administrator may change. For any other importer they are
ignored with a server log warning: an existing endpoint keeps its
values (an archived one stays archived) and a new one gets the defaults,
so check its rate limit and logging after the import. A new endpoint
with ``"active": false`` is not created and is listed under "Skipped".

Migration from 1.x
-------------------------------------------------------------------------

``kw_api_custom_endpoint`` moved onto the ``kw_api`` dispatcher
architecture (``ctx``) in ``18.0.2.0.0``, together with the rest of
the Kitworks API stack - see "Migration from 18.0.1.x" in
``kw_api/README.rst`` for the framework-wide Python API and security
changes.

Specific to this module:

- the ``18.0.2.0.0`` post-migration creates a log source for every
  pre-existing endpoint and forces ``respect_acl = False`` on all of
  them, preserving their previous superuser behaviour; review and
  enable ``respect_acl`` per endpoint deliberately after the upgrade.
- the ``18.0.2.2.0`` pre-migration checks for duplicate ``api_name``
  values before the ``UNIQUE(api_name)`` constraint is created. If any
  duplicates exist, it logs the offending ``api_name`` values with
  their endpoint ids and raises a ``ValueError``, which stops the
  ``-u`` update entirely - duplicates must be renamed or removed and
  the update re-run, since only one endpoint per ``api_name`` was ever
  reachable at ``/kw_api/custom/<api_name>`` in the first place.
