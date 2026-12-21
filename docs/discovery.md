# Discovery: the deck, reactions, admirers, matches, hiding

## The deck

`GET /deck` returns **your deck**: up to `deck.size` people, drawn at random from the pool. The size is the server's; a
client can't ask for more or fewer, and the route takes no `limit` or page size.

**A deck is stable, and you finish it before you get the next.**

- The server keeps your current deck. Every `GET /deck` returns the **same people, in the same order**, on any device and
  in any session, until you have decided on every one of them. Asking again doesn't bring other people.
- **To decide is to react or to hide.** Reacting to someone (`POST /react`) or hiding them (`POST /hide`) takes them out of
  your deck. There is nothing else you can do with a profile in it: no skip, no "not now".
- **When the last one is decided, the next `GET /deck` draws a new deck**, and keeps it. There is no way to ask for the next
  deck early. An empty list means nobody is available: nothing is kept, so someone who arrives later is found by a later request.
- **People who drop out on their own free their place and count as decided**: they hid you, were suspended or deleted,
  or a choice rule now keeps you apart. A deck doesn't gain newcomers while you work through it, and a place is never refilled.
- A deck is not a record of who was shown to whom: the server keeps only who is in each deck *now*, and a row goes as
  soon as it is decided.

The pool is everyone who is complete, **minus** people you reacted to, **minus** people who reacted to you (your
[admirers](#admirers)), **minus** hidden pairs, and subject to the mutual choice rules. It is the same for everyone: nothing can be bought to change what you see or its order.

A card is a `PublicProfile`: id, name, description, answers, choices, photos, and `socials` (null unless the server
shows them before a match). It carries no account details.

## React

`POST /react {profile_id, reaction}` returns `{matched, match}`.

- **A reaction is an emoji.** There is no reacting without one (see below).
- **The person you react to can see it.** You become one of their **admirers** (see below), and if they react back it is a
  match. Nobody else can see it, and the deck carries no marker: an admirer isn't in the deck at all.
- **Repeating** the same reaction is harmless. The **first reaction stands**: a different emoji is 409.
- Reacting to a profile you can't see is a 404. New reactions count towards the `react` rate limit; repeats don't.
- Two people who have reacted to each other are a **match**.

### The emoji

The reaction carries **one emoji**, and **the client decides which** (flags, skin tones and sequences like a family count as
one emoji):

```json
{ "profile_id": "...", "reaction": { "emoji": "❤️" } }
```

- **The server's only rule is that it is an emoji.** It publishes no list of allowed emoji, and has no default: a request
  with no `reaction`, with something that isn't exactly one emoji, or with anything else in it, is a 422.
- A reaction is about the person, never about a part of their profile: there is no reacting to a photo or an answer.
- A reaction is shown as `{emoji}`: to the person you reacted to as an admirer, and to both of you after a match.

## Admirers

`GET /admirers` returns **the people who have reacted to you and whom you haven't decided on**, each with the emoji they
sent: `[{profile, reaction: {emoji}}]`. `profile` is a card, like the deck's. It exists so you can **complete matches with
admirers first**: reacting to an admirer is a match. Admirers work just like the deck:

- **A batch is a random pick, and its size is its own setting.** It is up to `admirers.size` people (published in
  `GET /server`, and independent of `deck.size`), chosen at random from everyone who has reacted to you and whom you haven't
  decided on. It is **not a queue**: how long someone has waited gives them no priority.
- **A batch is stable.** Every `GET /admirers` returns the **same people in the same order**, on any device and in any
  session, until you have decided on every one of them. To decide is to react back (`POST /react`, which is a match) or to
  hide (`POST /hide`).
- **Only then are more shown.** When the last admirer in the batch is decided, the next `GET /admirers` draws a new random
  batch from the admirers who are left, and keeps it. Admirers who arrive while you work through a batch wait. There is no
  way to ask for the next batch early.
- **People who drop out on their own free their place and count as decided**: they hid you, were suspended or deleted, or a
  choice rule now keeps you apart. A place is never refilled. An empty list means nobody is waiting.
- **Admirers are not in your deck.** Someone who reacts to you moves from your deck, if they were in it, to your admirers,
  so each person is in one place and is decided on once. The same people rules apply as for the deck: complete profiles
  only, no hidden pairs, and the mutual choice rules.
- The server keeps only who is in each batch now, not who was shown before.

## Matches

`GET /matches` lists matches, newest first. Each has the person's profile **with social links**, `matched_at`, and
`their_reaction` and `your_reaction` (each `{emoji}`: every reaction has one).

## Hiding

`POST /hide {profile_id}` (204) is **one action for passing, unmatching and blocking.** All three mean *never*, for
both of you:

- It ends the match, if there is one, and deletes the reactions between you.
- Neither of you is shown to the other again. Any later action on them is a 404.
- The other person is **not told**.
- It can't be undone, and repeating it is harmless. A client that wants an undo can wait a few seconds before sending it.
- It works on anyone you can currently see (your deck or your matches). For anyone else it is a 404, so it can't be used to
  test which ids exist.

Clients word it by context: "Pass" or "Nope" on a card, "Unmatch" on a match, "Block" for someone you know.

Social links, once exchanged, live outside Heart: hiding can't take them back.
