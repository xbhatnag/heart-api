# Rate limits

One general limiter, with one limit per **action** (`rate_limits` in `GET /server`). A limit is
`{limit, window_seconds, cooldown_minutes}`, or null for none.

| Action | What it limits | Counted by |
|---|---|---|
| `login` | Login attempts (accounts and admin), password changes, deletions, reset confirmations | Network address (or the account, for password checks) |
| `signup` | Account creations | Network address |
| `upload` | Photo and selfie-pose video uploads | Account |
| `react` | **New** reactions (repeats and hiding are free) | Account |
| `email_code` | Confirmation codes sent to an address | Email address |
| `password_reset` | Password-reset requests | Network address, and email address |

## How a limit works

- A count starts with the first use and covers one window. A window that passes without reaching the limit starts again,
  so using something slowly never trips it: limits are about *pace*.
- **The use that reaches the limit is allowed and starts the cooldown.** The next one is refused with `429` and a
  `Retry-After` header (seconds). The refused action is not recorded, and trying again doesn't extend the cooldown.
- When the cooldown ends, the count starts again from zero.
- It is the same for everyone. Nothing lifts a limit for anyone, so it can't be bought.

## Notes

- Limits keyed by network address count a shared address (a household, an office) as one client. A server behind a
  proxy needs to say so (a server-side setting, not published) so the real address is counted.
- Login is throttled per address rather than locking an account, so nobody can lock someone else out.
- Defaults: login, signup, upload, email code and password reset are limited; reactions are not.
- `GET /transparency` publishes how often each limit was reached (see [transparency](transparency.md)).
