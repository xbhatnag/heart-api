# Admin

The admin handles legal and compliance work: finding an account, suspending it, deleting it. It is **not an account**.

- It is **one password**, no username, never in a config file. The server sets it from its own command line, and changing it
  ends all admin sessions.
- **Its own login and token:** `POST /admin/sessions {password}`. The token works only on `/admin/*`, and an account's
  token never does. Nothing in the API turns an account into an admin.
- Admin login is rate-limited like any login.

## Routes

| Route | |
|---|---|
| `GET /admin/accounts?email=` or `?profile_id=` | Find an account: its email, status, suspension note, and profile (including social links, so a complaint can be judged). Never a password or birth date. |
| `POST /admin/accounts/{id}/suspension {note}` | Suspend. The note is at most 500 characters. |
| `DELETE /admin/accounts/{id}/suspension` | Lift it. |
| `DELETE /admin/accounts/{id}` | Delete the account for good. |
| `GET /admin/audit` | What the admin has done. |

## Suspension

- The person can't log in: login answers `403 account_suspended` with the **note**, which the client displays.
- Their sessions end, and they are **hidden everywhere**: decks, matches, and any action on them is a 404. Their data is
  kept, so lifting the suspension restores everything.
- Their email stays reserved, so they can't sign up again as someone new. They can't delete themselves (they can't log in),
  so deletion can't dodge a suspension.
- **They are also told by email**, from `server.abuse_contact` (the reply address too, if one is set). To contest, they
  reply, and if the admin agrees they lift the suspension. Lifting also sends a short email. If the email can't be sent the
  suspension still takes effect, and the response says `notified: false`.

## The audit log

Each entry is `{id, at, action, ok}`: the time, the action, and whether it worked. The actions are `admin_login`,
`admin_login_failed`, `account_viewed` (even when nothing was found), `account_suspended`, `suspension_lifted`,
`account_deleted` and `admin_password_changed`.

- It **never says who an action was about**, and holds neither the note nor an id or email. So it can stay after an account
  is deleted.
- It can say the admin acted, not which person: there is one shared password.
- It is only as trustworthy as whoever controls the server's database.
- Rounded counts of suspended accounts and admin actions appear in the transparency statistics.

## Not here

There is no reporting route. `server.abuse_contact` is how people reach whoever runs the server.
