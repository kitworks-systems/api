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
``kw_log_body`` (set False to mask bodies in logs).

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

Wire compatibility (kept):

- routes, JSON response shapes and plaintext credentials sent by
  clients are unchanged; the server stores only digests.
- error responses: ``{"error": {"code", "message"}}``; 401 responses
  remain flat ``{"code", "message"}``.

Security defaults to review after upgrade:

- attachment routes (``/kw_api/attachment``, ``/kw_api/image``) stay
  anonymous unless ``kw_api.kw_api_key_attachment_required`` is
  enabled — review this setting on every production database.
- custom endpoints migrated from 18.0.1.x keep ``respect_acl = False``
  (legacy superuser behavior); new endpoints run with the rights of
  the token user. ``respect_acl`` applies to both fields-kind and
  function-kind endpoints.
- boolean settings are stored in ``ir.config_parameter`` as
  ``'True'``/``'False'``; a manually entered ``'False'`` string is
  treated as disabled (parsed with ``str2bool``).

Upgrade and rollback:

- take a database backup right before ``-u kw_api``; credential
  hashing is one-way, restoring the backup is the only rollback path
  and tokens issued after the upgrade will not survive it.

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
---------------------------

Only security and data-loss fixes are backported to 18.0.1.x for six
months after the 18.0.2.0.0 release. All feature work continues on
the new architecture.
