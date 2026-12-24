---
title: Custom endpoints. Messages and troubleshooting
---

# Messages and troubleshooting

Errors related to keys, tokens, pages and limits are described in the documentation of the Kitworks API module, page "Messages and troubleshooting". Below are only the messages of this module.

## Responses to the partner

| Code | Message | Cause and what to do |
|---|---|---|
| 404 | `404: Not Found` | there is no endpoint with this "Api Name", it is archived, or the record number in the URL has the wrong type |
| 405 | `405: Method Not Allowed` | the browser performs a CORS check and the endpoint has no permission |
| 403 | `403: List forbidden`, `403: Get forbidden`, `403: Create forbidden`, `403: Update forbidden`, `403: Delete forbidden` | the operation is disabled on the "Permits" tab |
| 403 | `403: API key is not allowed on this endpoint` | the endpoint is not in the key's "Allowed endpoints" |
| 400 | `Wrong ID` | the record does not exist, does not match "Domain", the user cannot see it or has no right to delete it, or the delete request has no number |
| 400 | `Endpoint domain is invalid` | error in "Domain". Set the condition again |
| 400 | `Wrong Settings` | error in the code, expression or "Response Function" name, or the code is empty. The text is in the server log or with the developer |
| 400 | `Required parameters are missing: ['<field>']` | the URL lacks a parameter for a field marked "Is Required" |
| 400 | `Data integrity error` | the data violates database constraints, for example uniqueness |
| 400 | `Unexpected error while saving data` | the record could not be saved: often rights are missing or a value has the wrong format |
| 400 | `ID is used from another model.` | the record cannot be deleted, others refer to it |
| 200 | `Object <record> was deleted` | the record is deleted |

## Request data validation (code 422)

| Message | Cause and what to do |
|---|---|
| `body.<field>: required property is missing` | a field required by "Validation" is missing |
| `body.<field>: expected <type>` | the value has the wrong type |
| `body.<field>: value is not allowed` | the value is outside the allowed list |
| `Missing required fields: <list>` | fields mandatory for the Odoo model were not sent |
| `Missing required field: <field>` | the same, detected while writing to the database |
| `Fields <list> on <model> are not writable without a data endpoint config` | "Data Endpoint" is not selected for the relational field |
| `Inline create of <model> requires a data endpoint config` | a related record can be created only with "Data Endpoint" |
| `Cannot resolve <model> reference (mode=<mode>)` | the record is not found and the mode does not allow creating |
| `Related <model> id <number> is not part of this record` | the line with this number belongs to another record |
| `Inbound relation nesting too deep` | the request has more than 5 levels of nesting |
| `Fetching binary data from a URL is not supported for security reasons; send a "data:" URI (data:<mediatype>;base64,<payload>) or a raw base64 string instead` | a link was sent instead of the file content |

Other messages with code 422 are checks of the Odoo model itself.

## Messages during configuration

| Message | What to do |
|---|---|
| "API name must be unique: it defines the /kw_api/custom/<api_name> route." | set a different "Api Name" |
| "Route path must be unique" | set a different "Route Path" |
| "Route path must start with "/" and contain only letters, digits, "_" and "-" in each "/"-separated segment (no dynamic converters, no trailing or repeated slashes)" | fix the URL format |
| "Route path must not start with /web, /odoo, /kw_api, /website, /my, /mail, /payment, /report, /jsonrpc, /xmlrpc, /websocket, /longpolling, /static, /base_static" | choose a different URL beginning |
| "Model ID Field not found in Model" | there is no such field in the model |
| "Model ID Field must be integer or char" | choose a numeric or short text field |
| "Request schema is not valid JSON: ..." | fix the JSON on the "Validation" tab |
| "Request schema must be a JSON object" | the schema must be an object in curly braces |
| "The selected value does not belong to field ..." | the default value was selected from another field |
| "The record with ID ... does not exist in model ..." | the selected record no longer exists |
| "Only System administrators can set the code snippet of a custom endpoint." | code is added by a user with the "Administration: Settings" right |
| "Only System administrators can change the security settings (Respect ACL / Run as user) of a custom endpoint." | the same for the "Security" tab |
| "Only System administrators can set the eval source of a custom endpoint field." | the same for the "Eval" expression |
| "Invalid JSON file: ..." | the import file is corrupted |
| "Expected a JSON array of endpoints" | the file does not contain a list of endpoints |

## Common situations

| What you see | What to check |
|---|---|
| The partner gets an empty list | "Domain", rights of the token user or "Run As User" |
| A filter changes nothing | the "Is Searchable" mark and the name from "Outbound Name" |
| A field is not written | "Is Changeable", the name from "Inbound Name", "Is Json Required" |
| After a record update a field reverted to the old value | "Is Set Default Value" in the [field settings](fields.md) |
| 401 with a correct key | the endpoint also requires a token |
