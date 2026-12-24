---
title: Swagger. Access and parameters
---

# Access and parameters

## Who can open the page

You need to be logged in to Odoo and have the "kw api: User" group or higher. The menu item is visible only to those who have access to the "API" menu (developer mode and the "Settings" app); others open the page by its URL.

Give a partner's developer without an account the description file, not access to your database.

Anyone who sees the page sees the structure of all active endpoints.

## System parameters

"Settings → Technical → Parameters → System Parameters".

| Parameter | Initial | Meaning |
|---|---|---|
| `kw_api_swagger.show_base_endpoints` | none | the value `True` adds password login, token renewal and deletion, and file URLs to the page |
| `web.base.url` | your site URL | the page sends trial requests to this address |

The module has no groups or background jobs of its own.

## What the browser needs

The page library is loaded from `cdn.jsdelivr.net`. The computer on which Swagger is opened must have access to this address.
