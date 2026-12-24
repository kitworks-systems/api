---
title: Kitworks API. Access rights
---

# Access rights

## Who sees the menu

To see the "API" menu, you need all of the following:

1. Developer mode enabled ("Settings", "Developer Tools" block, "Activate the developer mode").
2. Access to the "Settings" app: "Access Rights" or "Settings" is selected in the "Administration" field of the user form.
3. One of the "kw api" groups.

A user with the "Settings" right gets the "kw api: Admin" group automatically. Someone who has only a "kw api" group without access to the "Settings" app does not see the menu.

## Groups

Open "Settings → Users & Companies → Users", select a user and find the "kw api" field on the "Access Rights" tab.

![kw api and HTTP Request Log group fields on the user form](../img/user-access-rights.png)

| Action | "User" | "Manager" | "Admin" |
|---|---|---|---|
| View keys, allowed IPs and tokens | yes | yes | yes |
| Create and edit keys, allowed IPs and tokens | no | yes | yes |
| Generate a key value | no | yes | yes |
| Delete keys, allowed IPs and tokens | no | no | yes |

Each next group includes the rights of the previous one.

## Request log

The log belongs to the HTTP Request Log module and has its own rights.

| What you need | Which right |
|---|---|
| See the list of requests and sources | "Administration: Settings" |
| See headers, parameters, request body, response and error | additionally the "HTTP Request Log: Log Viewer" group |

Request bodies contain customer data, so grant "Log Viewer" only to those who investigate problems.

## User for an integration

A token acts on behalf of a specific Odoo user. Create a separate user for each external system and grant it only the rights needed for the exchange. Do not issue tokens to an administrator: the external system would get all of the administrator's rights.

When you terminate an integration, archiving the user is not enough: [delete the user's tokens as well](api-tokens.md).
