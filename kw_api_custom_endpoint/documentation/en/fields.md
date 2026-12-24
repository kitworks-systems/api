---
title: Custom endpoints. Fields
---

# Fields

The partner sees and changes only the fields you have added on the "Fields" tab.

## Add a field

1. On the "Fields" tab, click "Add a line".
2. Select "Model Field".
3. If needed, set "Outbound Name" (the name in the response) and "Inbound Name" (the name in the request).
4. Click "Save" in the field window, then save the endpoint.

![Field settings window](../img/endpoint-field-form.png)

## Field settings

| Field | Initial | Meaning |
|---|---|---|
| "Kind" | "Field" | "Field" returns a model field, "Eval" computes a value with a Python expression |
| "Outbound Name" | field name | the partner receives the value under this name |
| "Inbound Name" | field name | the partner sends the value under this name |
| "Is Searchable" | disabled | the list can be filtered by the field |
| "Is Changeable" | enabled | the field can be written on create and update |
| "Is Required" | disabled | see below |
| "Is Set Default Value" | disabled | substitute a value when the partner did not send one |

For fields that the partner should only read, uncheck "Is Changeable".

### Required parameter

In the current version, "Is Required" checks parameters in the request URL, not the JSON body, and applies to all operations, including reading the list. A partner who sent the value in the body will get "Required parameters are missing". To require fields in the request body, use the "Validation" tab.

### Default value

> The default value is substituted not only when a record is created but also when it is updated. If the partner changes only the name, a field with a default value will be overwritten with that value. Do not enable "Is Set Default Value" for fields that are edited in Odoo when the endpoint permits updates.

## Related records

For a relational field (for example, a contact's country), "Relation Display" defines what the partner will see.

| "Relation Display" | What is in the response |
|---|---|
| "Pure ID" | only the number |
| "Only ID" | an object with the number |
| "ID & name" | number and name |
| "ID & write_date" | number and modification date |
| "ID, name & write_date" | number, name and modification date |
| "Single field value" | the value of one field selected in "Relation Display Field" |
| "Data endpoint" | all fields of the endpoint from "Data Endpoint" |

For "Data endpoint", first create a separate endpoint for the related model and select it in "Data Endpoint".

## Writing related records

"Inbound Relation Mode" defines what to do with references in the partner's request.

| Mode | Behavior |
|---|---|
| "Link / Update" | links existing records; in line lists also adds and updates lines |
| "Link only" | only links existing records, does not create new ones |
| "Create" | allows creating a related record |
| "Find or Create" | searches by the match field, otherwise creates |
| "Find & Update or Create" | searches, updates the found record, otherwise creates |
| "Sync" | like find or create; removes lines that are not in the request |

"Match Field" sets the field used for comparison, for example a product reference. An empty value means the field from "Model ID Field" of the endpoint in "Data Endpoint", or the record number.

A related record can be created or its fields filled in only when "Data Endpoint" is selected: it defines which fields may be written. The "Sync" mode deletes lines, so enable it only if it is agreed that the partner always sends the full list.

## Files and images

The partner sends the content of a binary field in base64 format. `http://` or `https://` links instead of content are rejected.

## Computed value

The expression of a field with "Kind" "Eval" can be seen and changed only by a user with the "Administration: Settings" right: it runs with access to the database. For such a field, fill in "Outbound Name" and enter the expression on the "Code" tab of the field window. The list of available variables is shown on the "Help" tab.
