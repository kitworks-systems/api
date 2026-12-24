---
title: Custom endpoints. Security
---

# Security and rights

## Who configures

| Action | Which right |
|---|---|
| View endpoints and fields | "kw api: User" |
| Create, edit, delete, import | "kw api: Admin" |
| See and change the "Security" and "Code" tabs, "Eval" expressions | "Administration: Settings" |

The "API" menu is available only with access to the "Settings" app, see the "Access rights" page in the documentation of the Kitworks API module.

## On whose behalf a request is executed

![Security tab](../img/endpoint-security.png)

"Respect Acl" is enabled for new endpoints: a request with a token gets the rights of the token user. "Run As User" sets the user for requests that have no user of their own (for example, with a key only), or when "Respect Acl" is disabled.

| "Respect Acl" | Token in the request | "Run As User" | Rights of the request |
|---|---|---|---|
| enabled | present | any | of the token user |
| enabled | absent | set | of the specified user |
| enabled | absent | empty | of the public user |
| disabled | any | set | of the specified user |
| disabled | any | empty | full, no access check |

The token is taken into account only when the endpoint requires a token ("Is Token Required").

> Endpoints carried over from the old version of the module (before 18.0.2.0.0) have "Respect Acl" disabled. Review each one and enable the access check.

If the endpoint requires only a key, set "Run As User": a dedicated user with minimal rights.

## Restrict a key to certain endpoints

Fill in "Allowed endpoints" on the key form. An empty field means that the key works on all endpoints that require a key.

![A key restricted to one endpoint](../img/api-key-allowed-endpoints.png)

## Requests from a browser (CORS)

For a page on another site to be able to call an endpoint from the browser, CORS permission is required. There is no checkbox for it on the endpoint form. It is enabled with the `is_cors_required` value in the [import](export-import.md) file. Keep in mind that importing an existing endpoint resets some field settings.

From a browser, send the key or token in the `Authorization` header: the `api-key` header is not in the list of headers allowed for CORS.

## Before going live

1. Leave only the required operations in "Permits".
2. Add only the fields the partner should see. Do not expose passwords, keys and system parameters.
3. Restrict records with the "Domain" field.
4. Enable "Respect Acl" and give the integration user minimal rights.
5. Restrict the key in "Allowed endpoints" and "Allowed IPs".
