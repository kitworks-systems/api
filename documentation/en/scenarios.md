---
title: Kitworks REST API. Integration scenarios
---

# Typical integration scenarios

## Common process

```mermaid
graph LR
    a[Agree on data and direction] --> b[Create endpoints]
    b --> c[Issue a key or a user]
    c --> d[Verify on a test database]
    d --> e[Transfer settings to production]
    e --> f[Monitor the log and alerts]
```

## Expose a reference list or stock levels to an external system

Example: a website fetches changed products once an hour.

| Step | Solution |
|---|---|
| Endpoint | only "Is List Enabled" and "Is Get Enabled" |
| Identification | an API key, "Allowed IPs" of the website server, a "Run As User" with read-only rights |
| Changes only | the `update_date` parameter |
| Volume | paginated output |

## Accept orders or leads

Example: a mobile app creates requests with lines.

| Step | Solution |
|---|---|
| Endpoint | "Is Create Enabled", and "Is Update Enabled" if needed |
| Identification | a token of a dedicated integration user |
| Relations | "Find or Create" mode for a contact by external code, "Data Endpoint" for lines |
| Data quality | a schema on the "Validation" tab |

## Two-way exchange with an accounting system

| Step | Solution |
|---|---|
| Record matching | an external code in "Model ID Field" and "Match Field" |
| Rights | "Respect Acl", a dedicated user with minimal rights |
| Load | a request limit in the log source |
| Errors | "Alert On Error" to the responsible person |

The external system always initiates the exchange: Odoo does not send requests itself.

## Non-standard operation

Example: calculate a price by special rules or post a document. Ordinary fields are not enough here: you need an endpoint with "Kind" "Function" or "Code", or a separate module based on `kw_api`. Budget for developer work and code review.

## Hand the API description to a partner

Enable Swagger, agree on the list of endpoints and hand over the OpenAPI file. Run trial requests on a test database.
