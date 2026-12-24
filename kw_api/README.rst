Kitworks API
============

REST API framework for Odoo 18 built on the native Dispatcher
lifecycle. Provides token and api-key authentication with hashed
storage, unified request logging through ``kw_http_request_log``,
JSON/XML responses and pagination. Since 2.1.0: per-endpoint run-as
users, api-key endpoint scoping, rate limiting with 429/Retry-After,
JSON Schema request validation, code-kind endpoints, custom route
paths applied without restart and email alerts on error responses.

Defining endpoints (18.0.2.0.0+)
--------------------------------

.. code-block:: python

    from odoo import http
    from odoo.addons.kw_api.core.dispatcher import kw_api_route
    from odoo.addons.kw_api.core.exceptions import KwApiError


    class MyController(http.Controller):

        @kw_api_route(route='/kw_api/foo', methods=['POST'],
                      kw_token=True, kw_paginate=True)
        def foo(self, ctx, **kw):
            value = ctx.get_data_param_by_name('value', str)
            if not value:
                raise KwApiError('data_error', 'Value is required')
            return ctx.response.ok({'value': value})

Routing flags: ``kw_token``, ``kw_api_key``, ``kw_paginate``,
``kw_get_json`` (default True), ``kw_cors``, ``kw_log_source``,
``kw_log_body`` (set False to mask bodies in logs),
``kw_defer_log_body`` (set True on a route that checks credentials
itself: the request body is logged only after the controller calls
``ctx.allow_log_body()``).

Migration from 18.0.1.x
-----------------------

Python API (breaking):

- ``KwApi`` class and ``kw_api_wrapper`` decorator are removed.
  Replace ``@kw_api_route(...) + @kw_api_wrapper(token=True, ...)``
  with a single ``@kw_api_route(..., kw_token=True, ...)`` and change
  the endpoint signature from ``def foo(self, kw_api, **kw)`` to
  ``def foo(self, ctx, **kw)``.
- ``kw_api.data_response(data)`` → ``ctx.response.ok(data)`` or
  ``ctx.response.paginated(records, ctx.page_index, ctx.page_size)``.
- ``kw_api.err_response(...)`` → ``raise KwApiError(code, message)``.
- ``kw_api.ok_response(code, msg)`` →
  ``ctx.response.ok({'code': code, 'message': msg})``.
- ``kw_api.data`` / ``get_data_param_by_name`` /
  ``get_data_fields_by_name`` / ``remove_unchanged_param`` keep the
  same behavior on ``ctx``.
- ``kw.api.log`` model is removed; query ``kw.http.request.log``
  filtered by log source instead.
- ``kw.api.key.get_api_key()`` helper is removed; authentication is
  resolved by the dispatcher, custom code should use
  ``KwApiAuth.resolve(request, ctx.routing)``.

Response envelope for former ``type='json'`` endpoints (~14 client modules):

Before 18.0.2.0.0, kw_api endpoints were plain Odoo
``@http.route(type='json', ...)`` controllers, dispatched by Odoo's
native ``JsonRPCDispatcher``. Every response — success or error — was
wrapped in the JSON-RPC 2.0 envelope and returned with **HTTP 200**,
regardless of the actual outcome (``JsonRPCDispatcher.handle_error``
always answers through ``make_json_response(..., status=200)``).
``kw_api_route`` registers routes with ``type='kw_api'``
(``KwApiDispatcher``), which never wraps the payload in an envelope
and always sets the real HTTP status code
(``core/dispatcher.py::KwApiDispatcher.dispatch/handle_error``).

Before (``type='json'``, success)::

    --> POST /kw_api/foo
        {"jsonrpc": "2.0", "method": "call",
         "params": {"value": "x"}, "id": null}
    <-- HTTP 200
        {"jsonrpc": "2.0", "result": {"value": "x"}, "id": null}

Before (``type='json'``, error — note the HTTP 200)::

    <-- HTTP 200
        {"jsonrpc": "2.0",
         "error": {"code": 200, "message": "Odoo Server Error",
                    "data": {"name": "...", "message": "..."}},
         "id": null}

After (``kw_api_route``, success)::

    <-- HTTP 200
        {"value": "x"}

After (``kw_api_route``, error — real status code, flat body)::

    <-- HTTP 400
        {"error": {"code": "data_error", "message": "Value is required"}}

Clients that unwrap ``response.json()['result']`` or branch on
``response.json()['error']`` regardless of the HTTP status must be
rewritten to read the body directly and to check
``response.status_code``.

CORS and OPTIONS preflight (~9 client modules):

Previously each controller declared its own
``@http.route(..., methods=['OPTIONS'])`` handler and called the
removed ``kw_api.options_response(kw)`` helper to answer preflight
requests by hand.

Preflight is now handled by Odoo core for any route declared through
``@kw_api_route``: pass ``kw_cors=True`` (or a specific origin
string). Internally this sets the native Odoo ``cors`` routing
attribute (``core/dispatcher.py::kw_api_route``). Because
``KwApiDispatcher.pre_dispatch`` calls
``super().pre_dispatch(rule, args)`` first, Odoo's own
``Dispatcher.pre_dispatch`` runs before any kw_api code and:

- sets ``Access-Control-Allow-Origin``/``-Methods`` on every response
  of the route;
- for an ``OPTIONS`` request, also sets
  ``Access-Control-Allow-Headers``/``-Max-Age`` and aborts with a bare
  ``204`` response **before** the controller body (and before kw_api
  auth/pagination/logging) runs.

Delete the standalone OPTIONS route entirely and stop calling
``options_response`` — passing ``kw_cors=True`` on the existing route
is enough.

This only covers routes declared statically through ``@kw_api_route``.
Endpoints whose CORS policy is decided at runtime (as
``kw_api_custom_endpoint`` does per-endpoint, from a database field)
use a different, unrelated flag: ``ctx.routing['kw_cors_headers']``,
checked in ``KwApiDispatcher.post_dispatch`` to attach a fixed
``Access-Control-Allow-*`` header set (``core/dispatcher.py::
CORS_HEADERS``) to the response. Setting ``kw_cors_headers`` does
**not** short-circuit ``OPTIONS`` by itself — the controller still has
to detect ``OPTIONS`` and return a bare ``Response(status=204)``
itself (see ``kw_api_custom_endpoint``'s controller for the pattern).
New custom controllers built directly on ``@kw_api_route`` should use
``kw_cors``, not ``kw_cors_headers``.

``website=True`` and ``request.session`` are not available (3 client modules, hard blocker):

``kw_api_route`` always sets ``website=False, save_session=False``
(``core/dispatcher.py::kw_api_route``); these two are hardcoded in the
routing dict and are not exposed as kwargs, so they cannot be
overridden per endpoint.

- ``website=False`` means ``request.website`` is never bound, so any
  code path that depends on it — directly or through helpers from
  ``website``/``website_sale`` — is unavailable inside a kw_api
  endpoint.
- ``save_session=False`` sets ``request.session.can_save = False``
  (``odoo.http.Dispatcher.pre_dispatch``). ``request._save_session()``
  at the end of the request then no-ops, so anything an endpoint
  stores into ``request.session`` (e.g.
  ``request.session['sale_order_id'] = order.id``) is discarded and
  never reaches the session store for the next request.

Net effect: an endpoint that needs to read or persist
``request.session['sale_order_id']`` across requests (the
``kw_api_sale`` cart flow) cannot be ported to ``kw_api_route``
unchanged. There is no workaround within ``kw_api_route`` for this —
the cart/order identifier has to be carried explicitly by the client
(e.g. an order id round-tripped in the request/response body and
re-validated server-side on every call) instead of relying on the
Odoo web session. This needs a redesign of the affected endpoints, not
a compatibility flag.

``auth`` default changed from ``public`` to ``none``:

``kw_api_route`` sets ``'auth': kw.get('auth', 'none')``
(``core/dispatcher.py``). If an endpoint does not pass ``auth=``
explicitly, Odoo authenticates the request with
``_auth_method_none`` (``odoo/addons/base/models/ir_http.py``), which
resets ``request.env`` to ``uid=None`` — unlike ``auth='public'``,
which binds ``base.public_user``.

Consequence: unless ``kw_token``/``kw_api_key`` resolves a user
(``KwApiAuth.apply_to_env`` only calls
``request.update_env(user=...)`` when a token/api-key user was
actually found), ``self.env.uid`` is ``None`` inside the endpoint.
This affects ``env.company``, ``create_uid``/``write_uid`` on records
written without an explicit user, and any ``ir.rule``/record rule that
checks the current user or its groups.

Endpoints that need a concrete public user (the historical
``auth='public'`` behavior) must request it explicitly:
``@kw_api_route(..., auth='public', ...)``.

Pagination: ``paginated()`` takes a recordset, not a list (14 endpoints):

The old ``kw_api.data_response(data, paginate=True)`` accepted a plain
Python list and paginated it in Python.
``ctx.response.paginated(records, page_index, page_size, domain=None,
serializer=None)`` (``core/response.py``) expects ``records`` to be a
**recordset**: without an explicit ``domain`` it rebuilds one as
``[('id', 'in', records.ids)]`` and then calls
``records.search_count(domain)`` / ``records.search(domain,
offset=..., limit=...)`` on it itself, rather than slicing the
recordset you pass in.

Without ``serializer=``, the returned ``content`` is
``[{'id': rec.id} for rec in page]`` — **ids only**. This is a silent
change: the call still succeeds with ``200 OK`` and the pagination
envelope (``totalElements``, ``totalPages``, ``numberOfElements``,
``number``, ``last``) looks correct, but every ``content`` item only
carries ``id``.

Correct usage:

.. code-block:: python

    @kw_api_route(route='/kw_api/partners', methods=['GET'],
                  kw_token=True, kw_paginate=True)
    def list_partners(self, ctx, **kw):
        partners = ctx.request.env['res.partner'].search([])
        return ctx.response.paginated(
            partners, ctx.page_index, ctx.page_size,
            serializer=lambda recs: [
                {'id': p.id, 'name': p.name} for p in recs])

Exception → HTTP status map:

.. list-table::
   :header-rows: 1

   * - Raised
     - HTTP status
     - Notes
   * - ``KwApiError(code, message)``
     - 400 (default)
     - ``http_status`` defaults to 400 in ``KwApiError.__init__``
   * - ``KwApiError(..., http_status=422)``
     - 422
     - convention for schema violations; the framework does not
       validate request bodies on its own — call
       ``core/schema.py::validate_schema(value, schema)`` yourself and
       raise on a non-empty error list (this is what
       ``kw_api_custom_endpoint`` does for create/update payloads)
   * - ``KwApiError(..., http_status=429)``
     - 429
     - rate limit; a ``Retry-After: 60`` header is added automatically
       (``KwApiResponse.error``)
   * - ``odoo.exceptions.AccessDenied`` / ``AccessError``
     - 403
     - ``ODOO_EXCEPTION_MAP`` in ``core/dispatcher.py``
   * - ``odoo.exceptions.MissingError``
     - 404
     - ``ODOO_EXCEPTION_MAP``
   * - ``odoo.exceptions.UserError`` (incl. ``ValidationError``)
     - 400
     - ``ODOO_EXCEPTION_MAP``
   * - ``psycopg2.IntegrityError``
     - 400
     - the transaction is rolled back
       (``self.request.env.cr.rollback()``) before the response is
       built
   * - any other exception
     - 500
     - body is always
       ``{"error": {"code": "internal_error", "message": "Internal
       Server Error"}}`` — the real exception text is never sent to
       the client, only logged server-side
       (``KwApiDispatcher.handle_error``)

Wire compatibility (kept):

- routes and plaintext credentials sent by clients (login/password,
  bearer token strings) are unchanged; the server stores only
  digests. JSON response *shapes* are not unchanged for endpoints that
  used to be declared with ``type='json'`` — see "Response envelope
  for former ``type='json'`` endpoints" above.
- error responses on ``kw_api_route`` endpoints:
  ``{"error": {"code", "message"}}``; 401 responses remain flat
  ``{"code", "message"}``.

Server-side helpers that did not change:

These all still live on ``KwApiContext``
(``kw_api/core/context.py``) with the same signature and behavior as
before the rewrite — only the way you reach them changed (``ctx.*``
instead of ``kw_api.*``):

- ``ctx.get_data_param_by_name(param, data_type=None)`` and
  ``ctx.get_data_fields_by_name(field_list)`` — convenience wrappers
  bound to the parsed request body (``ctx.data``).
- ``KwApiContext.get_param_by_name(data, param, data_type=None,
  required_type=False)`` and ``KwApiContext.get_fields_by_name(data,
  field_list)`` — the same extraction/casting logic, but as static
  methods that take an arbitrary ``dict`` instead of ``ctx.data`` (use
  these for nested objects inside the body).
- ``KwApiContext.remove_unchanged_param(obj, data, field_list=None)`` —
  static method, diffs a record against incoming data and returns only
  the fields that actually changed (with correct handling for
  ``many2one``/``x2many``/date fields).

Security defaults to review after upgrade:

- attachment routes (``/kw_api/attachment``, ``/kw_api/image``)
  require an API key. Enable *Public attachment access*
  (``kw_api.kw_api_attachment_public``) only if an integration must read
  attachments without a key; uploads (``POST /kw_api/attachment``)
  always require an API key.

  .. warning::

     *Public attachment access* lets anyone read **every** attachment of
     the database without credentials: ids are sequential, so a client
     can enumerate them. With the setting off, **any** valid API key
     still reads every attachment of the database, whatever record it
     belongs to; attachment access rights are not checked. Give keys
     only to clients you trust with all files.
- custom endpoints migrated from 18.0.1.x keep ``respect_acl = False``
  (legacy superuser behavior); new endpoints run with the rights of
  the token user. ``respect_acl`` applies to both fields-kind and
  function-kind endpoints.
- boolean settings are stored in ``ir.config_parameter`` as
  ``'True'``/``'False'``; a manually entered ``'False'`` string is
  treated as disabled (parsed with ``str2bool``).

Three silent semantic changes to review together:

Each of these still returns ``200 OK`` — with different data than the
caller expects — instead of an explicit error, which makes them easy
to miss during migration testing:

- **body ``{"params": {...}}`` is no longer merged into endpoint
  kwargs.** ``ctx.parse_body()`` (``core/context.py``) detects a
  top-level ``"params"`` dict in the JSON body and only logs a server
  warning; it does not raise. If an endpoint reads a value straight
  from a keyword argument (``def foo(self, ctx, value=None, **kw)``)
  instead of ``ctx.get_data_param_by_name('value')``, ``value`` now
  silently keeps its default and the endpoint may still return 200
  with different/missing data. Endpoints that use
  ``ctx.get_data_param_by_name`` with a required param instead get an
  explicit 400 (``"<param>" is missing``), so migrating call sites to
  ``get_data_param_by_name``/``get_data_fields_by_name`` turns this
  silent case into a loud one.
- **an unconfigured sub-path is silently dropped from search, not
  rejected.** In ``kw_api_custom_endpoint``, a query filter like
  ``?partner_id__name__ilike=Alpha`` is only honored if the
  ``partner_id`` field has a ``data_endpoint_id`` configured
  (``get_requested_domain``/``get_search_field_map`` in
  ``kw_api_custom_endpoint/models/custom_endpoint.py``); otherwise the
  key is simply skipped (``if field_key not in field_map: continue``)
  and the request still returns 200 with a broader, unfiltered result
  set instead of a 400.
- **boolean ``ir.config_parameter`` values go through ``str2bool``**
  (see "Security defaults to review after upgrade" above) — a
  manually entered ``'False'`` string is now correctly treated as
  disabled, which is the opposite of Python's naive
  ``bool('False') == True``. Any toggle read this way can silently
  flip behavior on 200 responses after the upgrade if it was ever set
  as the literal string ``'False'``.

Upgrade and rollback:

- take a database backup right before ``-u kw_api``; credential
  hashing is one-way, restoring the backup is the only rollback path
  and tokens issued after the upgrade will not survive it.

Pre-``-u`` checklist:

- **duplicate ``api_name``.** ``kw_api_custom_endpoint``'s
  pre-migration for 18.0.2.2.0
  (``kw_api_custom_endpoint/migrations/18.0.2.2.0/pre-migration.py``)
  scans ``kw_api_custom_endpoint`` for duplicate ``api_name`` values
  and deliberately raises ``ValueError``, stopping the whole
  ``-u`` run, if any are found (only one endpoint per ``api_name`` is
  reachable at ``/kw_api/custom/<api_name>``, so duplicates are
  already dead routes). Rename or remove duplicates before upgrading
  if this module is part of the same install.
- **``DROP TABLE kw_api_log CASCADE``.** kw_api's own post-migration
  for 18.0.2.0.0
  (``kw_api/migrations/18.0.2.0.0/post-migration.py``) drops the
  legacy ``kw_api_log`` table unconditionally. Logs stored there are
  gone for good, and ``CASCADE`` will also drop any foreign key still
  pointing at that table from a module that has not been updated yet
  — check for such dependencies before running ``-u``.
- **backup for the one-way credential hashing** — see "Upgrade and
  rollback" above.
- **``respect_acl = False`` on existing endpoints** — see "Security
  defaults to review after upgrade" above.
- **modules depending on removed models/modules.** Check every
  installed module's ``depends`` for anything that no longer exists on
  this branch — e.g. the legacy ecommerce ``kw_api_response`` module
  depends on a ``kw_api_log`` *module* (distinct from the ``kw_api_log``
  *table* dropped above), which does not exist on any branch of this
  repository; such a module will fail to update rather than silently
  degrade, so it needs to be uninstalled or ported before ``-u``.

Behind a reverse proxy
----------------------

The API key IP allowlist (``Is IP required`` / ``Allowed IPs``), the
per-ip rate limit of a log source and the ``ip`` of request logs use the
client address Odoo sees (``REMOTE_ADDR``). Behind nginx or another
reverse proxy, both of these are required:

- run Odoo with ``proxy_mode = True``;
- let the proxy set ``X-Forwarded-Host`` and ``X-Forwarded-For`` (and
  ``X-Forwarded-Proto``).

``proxy_mode`` alone is not enough: Odoo applies the forwarded headers
only to a request that has ``X-Forwarded-Host``. If the proxy sends
``X-Forwarded-For`` but not ``X-Forwarded-Host``, Odoo ignores
``proxy_mode`` without any warning. For nginx::

    proxy_set_header X-Forwarded-Host $host;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;

If either part is missing, every request comes from the proxy address:

- IP allowlist: a key that allows the proxy address accepts every client,
  and a key that allows only real client addresses refuses all of them;
- rate limit: all clients share one per-ip limit, so one busy client
  causes ``429`` for the others.

To check the setup, open a request log and compare its ``ip`` with the
real client address. Enable ``proxy_mode`` only behind a proxy that sets
these headers itself, otherwise clients can set their own address.

Quick start
-----------

A ready-made Postman collection is shipped in
``kw_api/doc/postman_collection.json`` (token auth, custom endpoint
CRUD, attachments). The same flow with curl::

    curl -X POST $BASE/kw_api/auth/token \
        -H 'Content-Type: application/json' \
        -d '{"login": "admin", "password": "admin"}'
    curl $BASE/kw_api/custom/res.partner?pageSize=10 \
        -H "Authorization: Bearer $TOKEN"

Support policy for 18.0.1.x
----------------------------

Only security and data-loss fixes are backported to 18.0.1.x for six
months after the 18.0.2.0.0 release. All feature work continues on
the new architecture.
