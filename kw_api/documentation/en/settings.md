---
title: Kitworks API. Parameters
---

# Parameters

Open "Settings → API → API Settings", change the values and click "Save". The page is available to a user with the "Administration: Settings" right.

![API settings page](../img/settings-api.png)

## Tokens

| Field | System parameter | Initial | Meaning |
|---|---|---|---|
| "Token length" | `kw_api.kw_api_token_length` | 40 | number of random bytes the token is built from; the length of the token itself after the prefix does not depend on it |
| "Token prefix" | `kw_api.kw_api_token_prefix` | `access_token_` | text at the beginning of each new token |
| "Token expire after (hours)" | `kw_api.kw_api_token_expire_hours` | 24 | how many hours a token is valid |
| "Refresh token expire after (hours)" | `kw_api.kw_api_refresh_token_expire_hours` | 720 | for how many hours a token can be renewed without a password |
| "One token per user" | `kw_api.kw_api_one_token_per_user` | disabled | a new token deletes the previous tokens of this user |

Changing the lifetimes and the prefix affects only new and renewed tokens.

## Responses

| Field | System parameter | Initial | Meaning |
|---|---|---|---|
| "API JSON ensure_ascii" | `kw_api.kw_api_ensure_ascii` | disabled | Cyrillic characters in the response are encoded as `\uXXXX` |
| "Use result wrapper" | `kw_api.kw_api_user_result_wrapper` | disabled | a successful response is wrapped in a `result` field |
| "Use False if empty" | `kw_api.kw_api_use_false_if_empty` | disabled | an empty text field is returned as `false` instead of an empty string |
| "First page number" | `kw_api.kw_api_first_page_number` | 0 | does not affect responses in the current version: pages are always numbered from 0 |

Before changing "Use result wrapper" and "Use False if empty", agree on it with the partner: the response format will change for systems that are already connected.

## Language

| Field | System parameter | Initial | Meaning |
|---|---|---|---|
| "Language (locale) param name" | `kw_api.kw_api_update_lang_param_name` | `Accept-Language` | name of the header from which the response language is taken; the first two characters are used, for example `uk` |
| "Update lang from header" | `kw_api.kw_api_update_lang_from_header` | disabled | the language from the header is saved on the token user's form; does not work for custom endpoints in the current version |

## Security

| Field | System parameter | Initial | Meaning |
|---|---|---|---|
| "Api-Key Attachment Required" | `kw_api.kw_api_key_attachment_required` | disabled | an API key is required to work with files |
| "Accept legacy auth headers" | `kw_api.accept_legacy_headers` | enabled | the key and token can be sent in separate headers, not only in `Authorization` |

> **Warning.** While "Api-Key Attachment Required" is disabled, anyone, without a key or a password, can download any file from your database by its number and add their own. Enable this parameter on every production database. Details: [File access](files.md).

If you disable "Accept legacy auth headers", external systems will be able to send only one value. Endpoints that require both a token and a key will then respond with error 401. See [How to connect an external system](connection.md).

## Background jobs

The module has no scheduled actions of its own. Old log records are deleted by the "Cleaning up outdated logs" job of the HTTP Request Log module, once a day. See [Request log](request-log.md).
