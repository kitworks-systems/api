---
title: Swagger. Troubleshooting
---

# Troubleshooting

| What you see | Cause and what to do |
|---|---|
| "You are not allowed to access the Swagger documentation." | you do not have the "kw api: User" group |
| A login form instead of the page | log in to Odoo |
| An empty page without a list of operations | the browser did not load the library from `cdn.jsdelivr.net`; check the network and blockers |
| An endpoint is missing | it is archived, or all operations are disabled in "Permits" |
| A trial request does not get through | `web.base.url` differs from the address at which you opened the site |
| 401 on "Execute" | "Authorize" was not pressed, the value has expired, or the endpoint requires both a token and a key; for a key, check "Allowed IPs" |
| A generic object instead of a request body description | an endpoint with "Kind" "Function" or "Code" without a schema on the "Validation" tab |

The meaning of all codes is described in the documentation of the Custom API controller module, page "Messages and troubleshooting".
