# Legal documents and minimum age

## Documents

A server may define **Terms of Service**, **Server Rules** and a **Privacy Policy** (`legal.terms`, `legal.rules`,
`legal.privacy`). Each is Markdown with a `version` and an `updated_at`. Every document a server defines must be accepted.

- `GET /server` publishes each document's `version` and `updated_at`.
- `GET /legal/{document}` (public) returns `{document, version, updated_at, text}`, where `text` is the Markdown. A
  document the server doesn't define is a 404.
- **At signup** the request carries `accepted: {terms, rules, privacy}`, the version of each document the person saw. A
  missing one is a 422; a version that is no longer current is a 409 `legal_changed` (the client re-reads it).
- **When a document changes**, `GET /me` lists what must be accepted (`legal.accept_required`). Until the new versions are
  accepted with `POST /me/acceptances {accepted: {...}}`, every route answers `403 legal_acceptance_required` (with
  `accept_required`), **except** `GET /me`, `POST /me/acceptances`, `DELETE /sessions`, `DELETE /sessions/current` and
  `POST /me/deletion`: someone can always leave.
- The server keeps each acceptance as (document, version, time), and deletes them with the account.

## Minimum age

`age.minimum` (13 to 99, or null for no check) is published. When it is set, signup must carry `birth_date`.

- The server checks it against the minimum and then **discards it**: it is never stored, logged, or returned. The server
  keeps only that the check was made and against what minimum (`age_confirmed_at`, `age_minimum`).
- Too young is 403 `too_young`; nothing is created and no email is sent. A future date or one over 150 years ago is a 422.
- Validation errors never repeat the date.
- **The check is self-declared.** The server can't verify it. Raising the minimum later can't be applied to accounts that
  already exist, because their birth dates are gone.
