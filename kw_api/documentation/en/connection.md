---
title: Kitworks API. Connecting an external system
---

# How to connect an external system

## Before you start

1. Find out what the endpoint requires: a key, a token or both. For custom endpoints this is the "Requirements" tab.
2. If a key is needed, [create it](api-keys.md) and add the address of the partner's server.
3. If a token is needed, create a user for the integration with minimal [rights](access.md).
4. Make sure the site is available to the partner only over HTTPS.
5. Enable [file protection](files.md).

## What to give the partner

| What | Where to get it |
|---|---|
| endpoint URL | the URL field at the top of the endpoint form |
| API key | the window that appears after clicking "Generate / Regenerate API-key" |
| user login and password for a token | the user form |
| description of fields and operations | the Swagger page (Custom API Swagger UI module), if installed |

Send the key and password over a secure channel, separately from the URL.

## Which headers to use

| Value | Header | When it works |
|---|---|---|
| key or token | `Authorization: Bearer <value>` | always |
| token | `access-token` | when "Accept legacy auth headers" is enabled |
| key | `api-key` | when "Accept legacy auth headers" is enabled |

Write these names with a hyphen. Headers with an underscore (`access_token`, `api_key`) are often dropped by the web server, and the request gets error 401.

If the endpoint requires both a token and a key, the partner sends them in two separate headers, `access-token` and `api-key`. A single `Authorization` header is not enough for this.

## Check the connection

1. Ask the partner to send a trial request.
2. Open "Settings → Technical → HTTP Request Log → HTTP Request Logs".
3. Find the request and look at the "Code" column. A value of 200 means success; other codes are explained in the [table of messages](troubleshooting.md).
