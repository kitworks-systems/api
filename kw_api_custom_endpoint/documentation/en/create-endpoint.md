---
title: Custom endpoints. Creation
---

# Create an endpoint

## List and filters

"Settings → API → Custom Endpoint". Search works by name, model and "Api Name".

![List of endpoints](../img/endpoint-list.png)

## Steps

1. Click "New".
2. Select "Model". "Name" and "Api Name" are filled from the model; replace them with meaningful ones, for example `partners`. "Api Name" becomes part of the URL and must be unique.
3. If needed, set "Domain": a condition that records must match. For "Fields", records outside the condition cannot be read, updated or deleted. This condition is not checked when a record is created.
4. Add fields on the "Fields" tab. See [Fields](fields.md).
5. On the "Requirements" and "Permits" tabs, define what a request needs and which operations are permitted.
6. Save. The URL appears at the top of the form; copy it with the button next to it.

![Endpoint form with the Fields tab](../img/endpoint-form-fields.png)

## Main fields

| Field | Meaning |
|---|---|
| "Kind" | mode of operation: "Fields", "Function" or "Code" |
| "Model" | where the data comes from |
| "Model ID Field" | the field by which the partner specifies a particular record in the URL; initially `id`, only integers and short text are allowed |
| "Name" | a name for you |
| "Api Name" | part of the URL `/kw_api/custom/<api_name>` |
| "Route Path" | an additional custom URL, for example `/api/v1/partners`; empty means only the standard one |
| "Domain" | permanent record filter |

### Custom URL

"Route Path" starts with `/` and consists of Latin letters, digits, `_` and `-`. It must not start with `/web`, `/odoo`, `/kw_api`, `/website`, `/my`, `/mail`, `/payment`, `/report`, `/jsonrpc`, `/xmlrpc`, `/websocket`, `/longpolling`, `/static`, `/base_static`. A new URL works without restarting the server.

![Error caused by a forbidden custom URL](../img/endpoint-route-error.png)

## "Requirements" tab

![Requirements tab](../img/endpoint-requirements.png)

| Field | Initial | Meaning |
|---|---|---|
| "Is Paginated" | enabled | return the list in pages |
| "Is Token Required" | enabled | a token is required |
| "Is Api Key Required" | enabled | an API key is required |
| "Is Json Required" | enabled | read the request body as JSON; do not disable for creating and updating records |
| "Response format" | JSON | JSON or XML; the HTML value produces a JSON response |
| "Force Response Tz" | empty | time zone of dates in the response; empty means UTC |

A new endpoint requires both a token and a key. If the partner sends only one value, uncheck the extra box. How to send both is described in the documentation of the Kitworks API module, page "Connecting an external system".

## "Permits" tab

![Permits tab](../img/endpoint-permits.png)

| Field | Operation | Initial |
|---|---|---|
| "Is List Enabled" | get a list | enabled |
| "Is Get Enabled" | get one record | enabled |
| "Is Create Enabled" | create a record | disabled |
| "Is Update Enabled" | update a record | disabled |
| "Is Delete Enabled" | delete a record | disabled |

Enable only what the partner needs.

## "Logging" tab

![Logging tab](../img/endpoint-logging.png)

"Log enabled", "Retention time, days" and "Body limit, Kb" determine what is kept in the log. A value of 0 in "Retention time, days" disables recording, and with it the request limit and alerts. The limit and error emails are configured in the log source named after your endpoint (Kitworks API documentation, page "Request log").

The "Logs" button at the top of the form opens the requests of this particular endpoint. It appears after the first request.

## "Validation" tab

![Validation tab](../img/endpoint-validation.png)

Here you can describe, in JSON Schema format, what the body of a create or update request must contain. `type`, `required`, `properties`, `items`, `enum` are supported. A request that does not match the schema gets error 422. The schema is usually prepared by a developer.

## "Function" and "Code" modes

| "Kind" | When it is needed | What to fill in |
|---|---|---|
| "Fields" | read and write model fields | the "Fields" tab |
| "Function" | return the result of an existing model method | the "Function" tab: an unlabeled field where the method name is entered; a developer provides the name |
| "Code" | custom logic in Python | the "Code" tab; available only with the "Administration: Settings" right |

![Code tab](../img/endpoint-code.png)

The code runs with access to the database data. Add only code reviewed by a developer. The "Permits" boxes apply to these two modes as well.

## Disable or delete

Select the endpoint in the list and choose "Actions", then "Archive". An archived endpoint responds with 404. "Delete" removes the configuration permanently.
