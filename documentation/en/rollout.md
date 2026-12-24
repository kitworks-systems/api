---
title: Kitworks REST API. Implementation and limitations
---

# Implementation and limitations

## What to find out from the customer

| Question | What it affects |
|---|---|
| Which data to read and which to write | the list of endpoints and operations |
| Whether the system can send two headers | whether both a token and a key can be required |
| Whether the partner has a static IP address | "Is Ip Required" and "Allowed IPs" |
| How many requests per minute | limits |
| Whether Odoo needs to send events itself | this repository is not enough for that |
| How long to keep the log | "Retention time, days", database size |

## Before going live on a production database

1. Enable "Api-Key Attachment Required". Without it, files in the database are accessible without a password.
2. Make sure the API is available only over HTTPS, and that `proxy_mode` is enabled behind a proxy.
3. Create separate users and keys for each system.
4. Check "Respect Acl" on all endpoints, especially those carried over from the old version.
5. Do not install the test modules.
6. Set up error alerts.

## Limitations of the current version

| Limitation | Consequence for the project |
|---|---|
| The key limit does not apply when the request also contains a token | limit requests in the log source |
| Without the log there are no limits and no alerts | do not disable the log on endpoints where they are needed |
| "Is Required" checks URL parameters, not the request body | describe mandatory fields in "Validation" |
| A default value overwrites the field on update | do not combine it with the update operation |
| Import resets some field settings | check the fields after a transfer |
| CORS cannot be enabled from the endpoint form | a file import or a developer is needed |
| A key opens all attachments | issue keys only to trusted systems |
| Archiving a user and changing the password do not revoke tokens | delete the tokens when disconnecting an integration |

## Upgrading from 18.0.1.x

The move to 18.0.2.0.0 changed the response format and made developer code written for the previous version incompatible. Plan a check of all integrations and a database backup before the upgrade. Technical details are in the modules' `README.rst` files.
