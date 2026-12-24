---
title: Kitworks API. File access
---

# File access

The module opens URLs through which an external system can upload a file to Odoo and retrieve a file or an image from the database.

## Protect files

1. Open "Settings → API → API Settings".
2. Check "Api-Key Attachment Required".
3. Click "Save".
4. Issue [API keys](api-keys.md) to the systems that work with files.

![Api-Key Attachment Required parameter](../img/settings-api.png)

## What happens without protection

The parameter is disabled by default. In this state, anyone who knows the address of your server can, without a key or a password:

- retrieve any attachment in the database by iterating over numbers, including invoices, contracts and employee documents;
- upload their own files to the server.

Check this parameter on every production database after installing and upgrading the module.

## Limitations with protection enabled

Any valid API key opens all attachments: a key has no separate file permissions. Issue keys only to systems you trust, and restrict them by IP address.

File requests are written to a separate log source, "kw_api_attachment"; records in it are kept for 7 days.
