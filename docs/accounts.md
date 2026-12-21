# Accounts and sessions

An account is an **email address and a password**. There are no usernames: login is by email.

## Signup

`POST /accounts` with `{email, password, birth_date?, accepted}`.

| Status | Meaning |
|---|---|
| 201 | Created, unconfirmed. A six-digit code was emailed (`Code: 123456` on its own line). |
| 403 `too_young` | Younger than `age.minimum`. Nothing is created or sent. |
| 409 `email_in_use` | That address already has a **confirmed** account. (This does reveal which addresses are registered; the signup rate limit is the mitigation.) |
| 409 `legal_changed` | A document changed since the client read it (`changed` lists which). |
| 422 | A required field or acceptance is missing, or the address isn't at an allowed domain. |
| 429 | Too many signups from this network address. |

An address held only by an **unconfirmed** account never blocks its real owner: a new signup replaces it. Unconfirmed
accounts are deleted after `accounts.unconfirmed_hours` (24 by default).

## Confirming the email

- `POST /accounts/confirm {email, code}`: 200 when right. A wrong code is 400 `wrong_code` with `guesses_left`; no code,
  an expired one (15 minutes), or five wrong guesses is 409.
- `POST /accounts/resend {email}`: always 202, whether or not the address exists. A new code is sent only to an unconfirmed
  account, at most one a minute, and it voids the old one.

A person can't log in until the address is confirmed (403 `email_unconfirmed`).

## Login and sessions

- `POST /sessions {email, password}` returns `{token, account_id, expires_at}`. A wrong password and an unknown address
  give the **same** 401. A suspended account gets 403 `account_suspended` with the admin's `note`.
- A session ends at `expires_at` (`sessions.lifetime_days` after login), or after `sessions.idle_days` without use.
  Using it keeps it from going idle. An ended session is a 401.
- `DELETE /sessions/current` logs out; `DELETE /sessions` logs out **everywhere**.

## Passwords

- `PUT /me/password {current_password, new_password}` (204). It ends your *other* sessions and keeps this one.
- Reset: `POST /password-reset {email}` always answers 202 and sends a `Token: ...` line only to a confirmed, active
  account. `POST /password-reset/confirm {token, new_password}` (204) works once, within an hour, and ends every session.
  A bad, used or expired token is 409 `reset_token_invalid`.

## Deleting an account

`POST /me/deletion {password}` (204). It removes the profile, photos, reactions, matches, sessions and email, and frees the
address. It can't be undone. (It is a POST because many HTTP clients and proxies drop the body of a DELETE.)

## What isn't promised

The server checks that a link or an address is *present*, not that it belongs to the person. The email check proves
control of an address, not who someone is.
