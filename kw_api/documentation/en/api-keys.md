---
title: Kitworks API. API keys
---

# API keys

An API key identifies an external system, for example a warehouse or a website. It has no user rights of its own: the key only allows calling an endpoint that requires it.

## List

"Settings → API → API keys".

![List of API keys](../img/api-keys-list.png)

The key value is not visible in the list. The "API key (preview)" column shows the first and last four characters so that you can tell keys apart.

## Create a key

1. In the list, click "New".
2. Fill in "Name" (the system name) and "Code" (a short label for yourself).
3. Decide whether to restrict addresses. "Is Ip Required" is checked from the start, so without addresses on the "Allowed IPs" tab the key will not accept any request.
4. Click "Generate / Regenerate API-key".
5. In the "API key" window, copy the value and click "Close".

![API key form](../img/api-key-form.png)

![Window with the value of a new key (test value)](../img/api-key-reveal.png)

> The window warns: "Copy this key now. It is not stored anywhere and will not be shown again." Odoo stores only a hash of the key. If the value is lost, generate a new key.

## Form fields

| Field | Meaning |
|---|---|
| "Name" | the name; requests made with this key appear in the log under it |
| "Code" | a label for yourself, does not affect validation |
| "Is Ip Required" | accept the key only from allowed addresses |
| "Allowed endpoints" | endpoints where the key works; empty means all. The field appears with the Custom API controller module |
| "Rate Limit Per Minute" | how many requests per minute the key is allowed; 0 disables the limit |
| "Description" | notes |

In the current version, the "Rate Limit Per Minute" limit does not take effect for requests that send a token together with the key. For such endpoints, limit the number of requests in the [log source](request-log.md).

## Allowed addresses

On the "Allowed IPs" tab, add a line: "Name" (which server this is) and "Allowed IP-address" (a single address, no masks or ranges).

![Allowed IPs tab](../img/api-key-allowed-ips.png)

The server compares the address that Odoo itself sees. If Odoo is behind a proxy server and the `proxy_mode` parameter is not enabled in the configuration, all requests will have the proxy's address.

## Replace a key

Click "Generate / Regenerate API-key". The old value stops working immediately, so agree on the replacement time with the partner first.

## Revoke a key

1. Select the key in the list.
2. Open "Actions" and choose "Archive".

![Actions from the list of keys](../img/api-key-archive.png)

An archived key is not accepted. You can restore it with the "Unarchive" action: archived records are shown by a custom search filter on the "Active" field. Only "kw api: Admin" can delete a key permanently ("Delete").
