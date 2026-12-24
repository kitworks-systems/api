---
title: Kitworks API. Request log
---

# Request log, limits and alerts

Every request to the API is written to the log. Records are grouped by source: password login and the module's other URLs ("kw_api"), files ("kw_api_attachment") and each custom endpoint have separate sources.

## View requests

"Settings → Technical → HTTP Request Log → HTTP Request Logs". Developer mode and the "Administration: Settings" right are required.

![List of requests](../img/log-list.png)

| Column | Meaning |
|---|---|
| "URL" | request address |
| "Created on" | when the request arrived |
| "Method" | request type: GET, POST, DELETE |
| "Code" | response code |
| "Login" | login of the token user or name of the key |
| "Ip" | sender address |
| "Source" | log source |

## Request form

Headers, parameters, request body and response are visible only to the "Log Viewer" group. Passwords, keys and tokens are replaced with `***`.

![Request form](../img/log-form.png)

Look for the error text the partner received in the "Response" field. The "Error" field is not filled in for all errors.

A "Log Process Time" value of about 86399 means that the request took less than a second. This is a known calculation defect, not a delay of a whole day.

## Sources

"Settings → Technical → HTTP Request Log → HTTP Request sources".

![List of log sources](../img/log-source-list.png)

![Source with a limit and alerts](../img/log-source-form.png)

| Field | Meaning |
|---|---|
| "Type" | format of the request body in the log; for a custom endpoint also the response format |
| "Log enabled" | record requests |
| "Retention time, days" | how many days to keep records; 0 means do not record at all |
| "Body limit, Kb" | a larger body is stored as a file |
| "Rate Limit Per Minute" | how many requests per minute are allowed from one IP address; 0 disables the limit |
| "Alert On Error" | send an email about errors |
| "Alert Min Code" | the response code to send from, initially 500 |
| "Alert recipients" | users who will receive the email; their email must be filled in |
| "Alert Throttle Minutes" | minimum pause between emails of one source, initially 15; 0 means an email for every error |

Initial values of the module's sources:

| Source | Retention, days | Limit per minute |
|---|---|---|
| "kw_api" | 30 | 60 |
| "kw_api_attachment" | 7 | none |

## Request limit

When the limit is exceeded, the partner receives code 429 with the message "Too Many Requests" and a hint to retry in 60 seconds. Rejected requests are also written to the log and counted towards the limit.

> Limits and alerts are calculated from log records. If you disable "Log enabled" or set "Retention time, days" to 0, the request limit and error emails stop working.

## Cleanup

The "Cleaning up outdated logs" job deletes, once a day, records older than the source's retention period, and all records for sources with a period of 0. In HTTP Request Log versions before 18.0.0.7.0, a value of 0 meant keeping records without limit, so check the sources after an upgrade. You can check the job in "Settings → Technical → Automation → Scheduled Actions".
