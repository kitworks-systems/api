---
title: Kitworks API. Messages and troubleshooting
---

# Messages and troubleshooting

The partner sees the message from the response on their side, and you find it in the "Response" field of the [request log](request-log.md). Texts that have a translation in Odoo may arrive in the language of the request. The English originals are given below.

## Login, keys and tokens

| Code | Message | Cause and what to do |
|---|---|---|
| 401 | `No token were given or given wrong one` | the token was not sent, is wrong or has expired. The partner renews the pair or logs in again |
| 401 | `No API-key were given or given wrong one or not allowed request source ip` | the key was not sent, is wrong or archived, or the partner's address is not in "Allowed IPs". Compare "Ip" in the log with the allowed addresses; check the header name |
| 400 | `Wrong login / password` | wrong login or password, the user is archived or temporarily blocked after several failed attempts |
| 400 | `Wrong token` | the refresh token was not found. The partner logs in with a password |
| 400 | `No token were given or given wrong one` when renewing the pair | the refresh token has expired. The partner logs in with a password |
| 200 | `Token has been successfully deleted` | the token was deleted at the partner's request |

## Request format

| Code | Message | Cause and what to do |
|---|---|---|
| 400 | `JSON is invalid` | the request body is not valid JSON |
| 400 | `Failed to parse HTTP params` | the request parameters could not be read |
| 400 | `"<name>" is missing` | a mandatory field is missing in the request body |
| 400 | `"<name>" is not <type>` | the value has the wrong type |
| 400 | `"limit" is a reserved parameter used internally for search/pagination; use pageSize/pageIndex for pagination instead` | the parameters `limit`, `offset`, `order`, `model_name`, `domain`, `user` are forbidden. Use `pageSize` and `pageIndex` for pages |
| 400 | `Wrong pagination params` | `pageSize` or `pageIndex` is not a number |
| 400 | `Wrong pagination params: pageIndex must be >= 0` | negative page number |
| 400 | `Wrong pagination params: pageSize must be >= 1` | page size less than 1 |
| 400 | `Wrong pagination params: pageIndex/pageSize must not exceed <number>` | the value is too large |
| 400 | `Wrong pagination params: pageIndex * pageSize (used as the SQL OFFSET) must not exceed <number>` | the product of page number and page size is too large |
| 413 | `Request body is too large` | the request body exceeds the server limit |
| 429 | `Too Many Requests` | the per-minute limit is exceeded. The partner retries later, or you raise the limit |

## Files

| Code | Message | Cause and what to do |
|---|---|---|
| 400 | `No file with this id` | there is no attachment with this number |
| 400 | `File with FileID is missing from the system` | there is no attachment with this number |

## Rights and internal errors

| Code | Message | Cause and what to do |
|---|---|---|
| 403 | Odoo access error text | the token user lacks rights to this data |
| 404 | Odoo error text | record not found |
| 400 | Odoo error text | the data failed Odoo validation or violates database constraints |
| 500 | `Internal Server Error` | server error. Details are in the Odoo log and are not passed to the partner |

## Messages in the Odoo interface

| Message | When it appears and what to do |
|---|---|
| "API-key must be unique" | key values collided. Generate the key again |
| "Token must be unique", "Refresh token must be unique" | such a value already exists. Create a new record |
| "You are not allowed to access 'API Token' (kw.api.token) records." | a user with the "Access Rights" right but without a "kw api" group opens the user form. Add the "kw api: User" group to them |
| "You are not allowed to delete 'API Token' (kw.api.token) records." | "kw api: Manager" creates a second token for a user while "One token per user" is enabled. Create the token as "kw api: Admin" |

## Common situations

| What you see | What to check |
|---|---|
| No "API" menu | developer mode and [rights](access.md) |
| A new key immediately gets 401 | "Is Ip Required" is checked while "Allowed IPs" is empty |
| All requests in the log have the same IP address | Odoo is behind a proxy without `proxy_mode` |
| Requests are missing from the log | "Log enabled" and "Retention time, days" in the source; whether the request reaches the server |
| Error emails do not arrive | "Alert On Error", recipients' email, "Alert Min Code", a configured outgoing mail server |
