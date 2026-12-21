# Conformance suite

`conformance/` is a **black-box** test suite. It takes a base URL and speaks HTTP, so it can check any server, in any
language, against this spec.

```
cd conformance
HEART_BASE_URL=http://127.0.0.1:8000 \
HEART_ACCOUNTS=accounts.json \
HEART_ADMIN_PASSWORD='the admin password' \
uv run pytest
```

## What it is given

- `HEART_BASE_URL`: the server.
- `HEART_ACCOUNTS`: a JSON list of `[{ "email": ..., "password": ... }]`: **already-registered, already-confirmed**
  accounts, ideally six or more. They need no profile; the suite builds each one from what `GET /server` says the server
  requires.
- `HEART_ADMIN_PASSWORD`: the admin password (tests of `/admin/*` are skipped without it).

## What it tests, and what it doesn't

**Tested:** `GET /server` against the schema, login and logout, sessions, password change (and back), profiles and the
rules the server publishes, photos (including metadata removal), the selfie-pose video where the server uses it (which makes it required of every account, so
the suite makes one for each account as part of its setup, and checks the first one's steps as they happen: asking for a pose, the
upload, metadata removal; then its finality and who may fetch it; a pose *expiring* needs a clock, so a server's own tests cover that), the deck, reactions, admirers, matches, hiding, the
transparency statistics where the server publishes them, and the admin routes (finding, suspending and lifting, and the audit
log).

**Only checked for shape:** the rate limits. The suite verifies that `GET /server` publishes them well-formed (and that the
statistics cover exactly the limited actions), but it never trips one: a limit reached from the suite's own address would block
every other test. A server's own tests cover the limiter's behaviour.

**Not tested:** account management: signup (including the age check and the acceptance of legal documents), email
confirmation, password reset, and account deletion. The suite never touches email. A server's own tests cover those. How
the accounts get registered is outside the spec; a server provides its own way for a test run (for `heart-server`, that
is `heart-server test-accounts`).

## Things to know

- **State is permanent.** Reactions and hides can't be undone, and the suite can't delete accounts. N accounts give N(N-1)/2
  pairs, and a test that needs a fresh pair (a match, a hide) uses one up. **Run it against a disposable server**, with
  fresh accounts for each run. Tests skip, saying so, when the pairs run out.
- **Settings that make a run practical:** a small `deck.size` and `admirers.size` (the admirer tests need more accounts than a batch holds), relaxed rate limits (or the suite will trip them), and a
  session lifetime of more than a few minutes. Tests skip when a server's settings make a check impossible.
- **Optional features are skipped, not failed:** transparency and rules a server doesn't publish are tested only
  where the server offers them. The admin tests need `HEART_ADMIN_PASSWORD`.
- **Each test either passes or says why it skipped.** A suite that skips most of its tests has told you little, so look at
  the skip reasons.
