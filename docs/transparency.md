# Transparency statistics

Off by default. When on, `GET /transparency` (public, no login) returns live statistics about the whole server. `GET
/server` says whether it is on and the `round_to`.

## What is published

| | |
|---|---|
| `profiles`, `visible_profiles` | Profiles created, and profiles other people can see right now. |
| `active_7d`, `active_30d`, `new_profiles_30d` | Activity and growth. |
| `matches`, `matches_30d` | Matches that exist now, and matches made in the last 30 days. |
| `hides_7d`, `hides_30d` | Pairs hidden (every pass, unmatch and block). |
| `matches_ended_7d`, `matches_ended_30d` | The hides that ended a match. |
| `suspended` | Accounts suspended right now. |
| `admin_actions_7d`, `admin_actions_30d` | Suspensions, lifted suspensions, deletions and password changes by the admin (not logins or lookups). |
| `rate_limits` | For each limited action: `tripped_7d`, `tripped_30d`, `in_cooldown`. |

`tripped` counts **limits reached**, not requests refused: one client hammering counts once. Limits keyed by network
address or email are not keyed by person, so say "limit trips", never "people".

## How it stays privacy-preserving

- **Every number is a range**, `{at_least, fewer_than}`, `round_to` wide (at least 5), so a group smaller than 5 can't be picked out. A
  fixed range, unlike random noise, can't be averaged away by asking repeatedly.
- **A server may publish exact counts** with `round_to: null`. The shape is the same (ranges one wide), `round_to` is null in
  `GET /server` and `GET /transparency` so it can't be hidden, and the cost is real: "1 suspended" can single someone out,
  and anyone polling sees each join, match or hide as the count moves.
- **Nothing is about any one person.** No ids, names or per-profile data.
- **"Active" needs a record, so the server keeps the least it can:** the *day* (not the time) each account was last active,
  updated at most once a day, never in any response, and only while statistics are on.
- **History is an anonymous daily tally**, with no account in it: hides, matches ended, and limit trips. A hide deletes the
  match, and a trip is about a client, so a count is the only way to keep them. Tallies start from zero when statistics are
  turned on.
- Counts are computed when asked, so they're current.
