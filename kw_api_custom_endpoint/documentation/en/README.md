---
title: Custom endpoints. Overview
---

# Custom endpoints (Custom Endpoint)

Ukrainian: [../README.md](../README.md)

The module lets you expose Odoo data to an external system without programming. You choose a model (for example, contacts), a list of fields and the permitted operations, and the module serves them at a separate URL.

It is configured by an administrator with the "kw api: Admin" group. Keys, tokens and the log are described in the documentation of the Kitworks API module.

## How it works

| Step | Who | Where to see it |
|---|---|---|
| Create an endpoint and choose fields | administrator | "Custom Endpoint" |
| Restrict operations and rights | administrator | "Permits", "Requirements", "Security" tabs |
| Issue a key or a token | administrator | "API keys", "API token" |
| Read or write data | external system | outside Odoo |
| Check requests | administrator | the "Logs" button on the endpoint form |

## Menu

- "Settings → API → Custom Endpoint": list of endpoints.
- "Settings → API → Import endpoints": transfer of settings from a file.

The menu is visible only in developer mode.

## Further reading

- [Create an endpoint](create-endpoint.md)
- [Fields](fields.md)
- [Search and pagination](search-and-pages.md)
- [Security and rights](security.md)
- [Transfer between databases](export-import.md)
- [Messages and troubleshooting](troubleshooting.md)
