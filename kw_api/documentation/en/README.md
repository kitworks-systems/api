---
title: Kitworks API. Overview
---

# Kitworks API

Ukrainian: [../README.md](../README.md)

The module gives external systems access to Odoo over HTTP. You issue such a system a key or a token, and the module checks it, writes the request to the log and, if needed, limits the number of requests. Which data exactly to expose is configured by other modules, for example Custom API controller.

Everything described here is done by the Odoo administrator.

## How a connection works

| Step | Who | Where to see it |
|---|---|---|
| Issue a key or a user for a token | administrator | "API keys", "API token" |
| Hand the key or login to the partner over a secure channel | administrator | outside Odoo |
| Send a request | external system | outside Odoo |
| Check what arrived and what the server answered | administrator | "HTTP Request Logs" |

## Menu

The "API" menu is located in the "Settings" app and is shown only in developer mode. Path: "Settings → API".

![API menu in the Settings app](../img/menu-api.png)

| Item | What it opens | Module |
|---|---|---|
| "API keys" | keys of external systems | Kitworks API |
| "API token" | temporary user tokens | Kitworks API |
| "API Settings" | parameters | Kitworks API |
| "Custom Endpoint", "Import endpoints" | custom endpoints | Custom API controller |
| "Swagger" | endpoint description for the partner's developer | Custom API Swagger UI |

The "API Settings" item is the last one in the menu.

## Further reading

- [Access rights](access.md)
- [Parameters](settings.md)
- [API keys](api-keys.md)
- [Tokens](api-tokens.md)
- [How to connect an external system](connection.md)
- [File access](files.md)
- [Request log, limits and alerts](request-log.md)
- [Messages and troubleshooting](troubleshooting.md)
