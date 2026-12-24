---
title: Custom endpoints. Transfer
---

# Transfer between databases

Endpoint settings are saved to a JSON file and loaded into another database.

## Export

A single endpoint: the "Export JSON" button on the form. Several endpoints:

1. Select them in the list.
2. Open "Actions" and choose "Export endpoints (JSON)".
3. Save the file `kw_api_endpoints_export.json`.

![Export of selected endpoints](../img/endpoint-export-action.png)

A user without the "Administration: Settings" right gets a file without code, "Eval" expressions, the "Run As User" user and alert recipients.

The file remains in the database as an attachment. It describes the structure of your API, so do not forward it to third parties. While "Api-Key Attachment Required" is disabled in the API settings, this attachment can be downloaded without a password.

## Import

1. Open "Settings → API → Import endpoints".
2. Select "JSON file".
3. Select "Mode".
4. Click "Import".

![Import window](../img/endpoint-import.png)

| "Mode" | Behavior |
|---|---|
| "Update existing by API name" | updates the endpoint with the same "Api Name", otherwise creates one |
| "Create new only" | only creates; if the "Api Name" is already taken, a uniqueness error occurs |

![Import result](../img/endpoint-import-result.png)

The result shows "Created", "Updated" and, if any, a "Skipped" list (endpoints whose models are not present in the database).

## What is not transferred

> When updating an existing endpoint, the import deletes its fields and creates them anew. The file does not contain the "Is Required", "Is Set Default Value" (with values), "Inbound Relation Mode" and "Match Field" settings, so they revert to their initial values. Before importing, write these settings down and restore them afterwards.

Also not transferred:

- keys, tokens and the "Allowed endpoints" binding;
- the pause between emails, "Alert Throttle Minutes";
- fields that do not exist in the model of the new database (skipped without a message);
- code, "Eval" expressions, "Run As User" and a change of "Respect Acl", if the import is done by a user without the "Administration: Settings" right.
