---
title: Kitworks REST API. Repository overview
---

# Kitworks REST API for Odoo 18

Ukrainian: [../README.md](../README.md)

This repository lets you connect external systems to Odoo through a REST API: an online store, a warehouse, a mobile app, BI reports or a customer's own development. This document is written for a business analyst: what can be done, which modules are needed for it and what to consider during implementation.

## Capabilities

| Need | How it is covered |
|---|---|
| Expose Odoo data (lists, individual records) | custom endpoints, no programming |
| Accept data: create, update, delete records | custom endpoints with permitted operations |
| Related records in a single request (an order with its lines) | field settings and the relation write mode |
| Custom logic per request | an endpoint with code or a model method; a developer is required |
| Identify an external system | an API key restricted by IP and by a list of endpoints |
| Act on behalf of a user with that user's rights | a token renewed with a refresh token |
| Load control | a per-minute request limit for a key and for an IP address |
| Incident analysis | a request log with secrets hidden, error emails |
| File exchange | URLs for uploading and downloading attachments |
| API description for a partner | a Swagger page and an OpenAPI 3.0 file |

What the repository does not do: it does not send data out on its own initiative (there are no webhooks or queues) and it contains no ready-made integrations with specific services.

## Modules

| Module | Responsibility | For a production database |
|---|---|---|
| `kw_api` (Kitworks API) | keys, tokens, parameters, files, limits, alerts; the base for an API written by a developer | required |
| `kw_api_custom_endpoint` (Custom API controller) | endpoints configured from the interface, and their transfer between databases | when the API is configured without code |
| `kw_api_swagger` (Custom API Swagger UI) | interactive description of custom endpoints | as needed |
| `test_kw_api_custom_endpoint` | automated tests for endpoints | do not install |
| `test_kw_api_logs` | automated tests for the log | do not install |

## Dependencies

```mermaid
graph TD
    swagger[kw_api_swagger] --> custom[kw_api_custom_endpoint]
    custom --> api[kw_api]
    custom --> html2text[Python: html2text]
    api --> log[kw_http_request_log]
    api --> mixin[kw_mixin]
    api --> generic[generic_mixin]
    api --> core[base, mail]
    tcustom[test_kw_api_custom_endpoint] -.-> custom
    tlogs[test_kw_api_logs] -.-> api
```

`kw_http_request_log` and `kw_mixin` come from the Kitworks `base-addons` repository, `generic_mixin` from `crnd-inc/generic-addons`.

## Further reading

- [Typical integration scenarios](scenarios.md)
- [Implementation and limitations](rollout.md)

User guides are located in the modules: [Kitworks API](../../kw_api/documentation/en/README.md), [custom endpoints](../../kw_api_custom_endpoint/documentation/en/README.md), [Swagger](../../kw_api_swagger/documentation/en/README.md).
