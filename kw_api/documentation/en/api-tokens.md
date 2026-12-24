---
title: Kitworks API. Tokens
---

# Tokens

A token is a temporary pass of an Odoo user. A request with a token is executed with that user's rights. Together with the token a refresh token is issued, with which the external system obtains a new pair without a password.

Tokens are usually not created manually: the external system obtains them itself using the login and password of its user. You see the issued tokens and revoke them if needed.

## List

"Settings → API → API token".

![List of tokens](../img/api-token-list.png)

| Column | Meaning |
|---|---|
| "Token (hash)" | a hash of the token, not the token itself |
| "Is Expired" | the token has expired |
| "Expire Date" | until when the token is valid |
| "User" | on whose behalf requests are executed |
| "Refresh token (hash)" | a hash of the refresh token |
| "Is Refresh Token Expired" | the pair can no longer be renewed |
| "Refresh Token Expire Date" | until when the pair can be renewed |

## States

| State | When it occurs | What the external system should do |
|---|---|---|
| Valid | "Is Expired" is not checked | use the token |
| Token expired, refresh valid | only "Is Expired" is checked | renew the pair with the refresh token |
| Both expired | both fields are checked | log in again with login and password |

## Create a token manually

Needed when the partner cannot log in with a password.

1. Click "New". The "Token (hash)" and "Refresh token (hash)" fields are already filled with new values.
2. **Copy both values before saving.** After saving, hashes remain in their place and the token cannot be recovered.
3. Select "User".
4. Check "Expire Date" and "Refresh Token Expire Date".
5. Save the record.

![A new token before saving (test values)](../img/api-token-new.png)

## Tokens on the user form

The user form has an "API Token" tab with the user's tokens. A line added here via "Add a line" also shows only the hash after saving, so use the form from the "API token" menu to issue a token.

![API Token tab on the user form](../img/user-api-token.png)

## Revoke a token

Delete the token record in the list or on the user form. Only "kw api: Admin" can delete it. The external system can also delete its own token on logout.

> Archiving a user and changing the user's password do not revoke issued tokens. The token keeps working, and new pairs can be obtained with the refresh token. To close access, archive the user (this blocks password login) and delete all of the user's tokens.

## One token per user

If "One token per user" is enabled, a new login deletes the user's previous tokens. Do not enable it when several partner servers work under one login: they will disconnect each other.
