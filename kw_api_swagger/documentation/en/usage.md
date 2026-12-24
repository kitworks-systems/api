---
title: Swagger. Using the page
---

# Using the page

## Open

Log in to Odoo and choose "Settings → API → Swagger" (developer mode) or open the URL `<your site>/kw_api/swagger/`.

![Swagger API documentation page](../img/swagger-ui.png)

Each line is an endpoint operation. Click a line to see the parameters, a sample response and error codes. The description in OpenAPI 3.0 format is available via the link under the heading and can be handed to a partner as a file.

URLs of the form `/kw_api/custom/<api_name>` are shown. Custom URLs from "Route Path" are not displayed on the page.

## Run a trial request

1. Click "Authorize".
2. Paste a token or an API key into the "Value" field, click "Authorize", then "Close".
3. Expand the required operation and click "Try it out".
4. Fill in the parameters and click "Execute".
5. The server response appears below.

![Authorization window](../img/swagger-authorize.png)

![Operation with expanded parameters](../img/swagger-try-it-out.png)

> A trial request is executed for real: create, update and delete change the database data. On a production database, perform only reads.

The page sends a single value. An endpoint that requires both a token and a key will respond with error 401. Test such endpoints with the partner's tool that sends two headers: `access-token` and `api-key`.
