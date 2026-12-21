# Overview

## What people do

1. **Join** in separate stages, each its own request: an account (`POST /accounts`, then confirm the emailed code),
   a profile (`PUT /me/profile`), and photos (`POST /me/photos`). A server can also require a **selfie-pose video** of
   every profile: a few seconds of the person holding a pose the server picked at random, uploaded within a short time, final once sent, and
   shown to everyone who can see the profile (the server never judges it), to make fake profiles harder.
2. **Find people** with `GET /deck`: a small deck of people they haven't decided on. It stays the same until they have
   reacted to or hidden everyone in it, and then the next deck comes.
3. **React** to someone (`POST /react`), with an emoji of the client's choosing. They can see it, as one of their
   **admirers** (`GET /admirers`: the people who reacted to them, as a stable random batch like the deck, so they can
   complete matches with admirers first). When they react back it's a **match**.
4. **Reveal on match.** Matched people see each other's social links (`GET /matches`). Heart has no chat: the links are
   how people reach each other.
5. **Hide** someone (`POST /hide`) to pass, unmatch or block. It always means "never", for both of you.

## What a server declares

`GET /server` (public) is the server's whole declaration. It has no instructions to clients, only facts:

| Key | What it says |
|---|---|
| `api_version` | The spec version this server implements. |
| `server` | Name, description, and `abuse_contact` (an email address, or null). |
| `profile` | The description, photo, selfie-pose video, social-link, question and multiple-choice rules. |
| `deck` | `size`: how many people a deck holds. |
| `admirers` | `size`: how many admirers a batch holds. Its own setting, not the deck's. |
| `accounts` | Email domain restriction, and how long an unconfirmed account lives. |
| `age` | `minimum`: the minimum age, or null. |
| `legal` | The version and date of each legal document the server defines. |
| `sessions` | Session lifetime and idle limit. |
| `rate_limits` | One limit per action, or null. |
| `transparency` | Whether statistics are published, and how they are rounded. |

The schema is `spec/server-info.schema.json`.

## Conventions

- **Authentication** is `Authorization: Bearer <token>`. Account tokens come from `POST /sessions`; the admin's token
  comes from `POST /admin/sessions` and works only on `/admin/*`.
- **Ids** are opaque strings. A profile's id is the id of its account.
- **A profile you can't see is a 404**, exactly like one that doesn't exist: hidden pairs, people kept apart by
  choice rules, incomplete or suspended accounts. Nothing reveals which.
- **Errors** are `{"detail": "..."}`, sometimes with extra fields (`accept_required`, `guesses_left`,
  `retry_after`...). Validation errors (422) say where the problem is and never repeat what was sent.
- **Rate limits** answer `429` with a `Retry-After` header.
- **Times** are ISO 8601 in UTC.
