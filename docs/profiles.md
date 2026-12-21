# Profiles

## Stages and completeness

Joining is three stages, each its own request, so different clients can do them and each can be retried:

| Stage | Request |
|---|---|
| 1. Account | `POST /accounts`, then confirm the email |
| 2. Profile | `PUT /me/profile` (create or replace; 201 the first time), `PATCH /me/profile` (change parts) |
| 3. Photos, and where the server uses them a selfie-pose video (required of everyone) | `POST /me/photos`, `DELETE /me/photos/{id}`; `POST /me/selfie-pose/challenge`, `POST /me/selfie-pose` |

`GET /me` says where you are: `profile_created`, `photos_missing`, `selfie_pose_missing` and `complete`. **Until you are
complete you are hidden from everyone's deck** and can't use the deck, react or hide (403 `profile_incomplete`, with
`missing` listing what: `profile`, `photos`, `selfie_pose`). Completeness is worked out from the current state: deleting a
photo below the minimum hides the profile again.

## The selfie-pose video

Against fake profiles and misleading photos, a server can ask for **a short video of the person holding a pose the server
picked at random**. The server never checks the pose, or that the person in the video is the person in their photos. It
makes the evidence hard to fake and puts it in front of everyone who can see the profile, who judge it themselves.

1. **Be given a pose**: `POST /me/selfie-pose/challenge` → `{pose, seconds, expires_at}`. The server picks the pose at
   random from a list that is not published, and **starts the clock**: the video must be uploaded before `expires_at`
   (`profile.selfie_pose.timeout_seconds` from now). Asking again before then returns the same pose (so asking is no way to
   draw an easier one); asking after it has expired draws a new one, never the one just missed.
2. **Record `seconds` of video** holding the pose, and **upload it**: `POST /me/selfie-pose` (multipart `file`). The server
   only sees the upload, so everything before it is the client's: a client can let the person watch the recording and retake it
   (the pose stays the same) for as long as `timeout_seconds` allows, which is why the default is ten minutes. Only the
   video they send is kept.
3. **It is final.** One video per account, **never replaced and never deleted**: a second challenge or upload is a 409
   `selfie_pose_set`, there is no `DELETE` or `PUT`, and only deleting the account removes it. What is stored with it is the
   pose *the server gave*, never anything the client sends.
4. **Everyone who can see the profile sees it**: `selfie_pose: {pose, url, recorded_at}` on a profile in the deck, in
   admirers and in matches, and on `GET /me`. `url` is fetched (with the login) from `GET /selfie-poses/{profile_id}`, under
   the same rules as a photo: your own, or the profile of someone you can see or are matched with, else 404. `recorded_at`
   is when the server received it.

| Refusal | When |
|---|---|
| 409 `pose_not_requested` | An upload with no pose given first. |
| 409 `pose_expired` | The upload came after `expires_at`. Ask again. |
| 409 `selfie_pose_set` | You already have one. |
| 413 / 415 | Larger than `max_megabytes`; not MP4, QuickTime or WebM (recognised from the bytes), or damaged. |
| 422 | The server doesn't use the feature, or the file says it is not within a second of `seconds` long. |

A refused upload does not use up the pose: a person who sent the wrong file can send the right one within the time.
Uploads count against the `upload` rate limit.

**Metadata is removed**, as with photos: location, device and date information is blanked before the video is stored
(MP4 and QuickTime `udta`, `meta`, `uuid` and XMP boxes and the header times; a WebM's tags, title and date), without
re-encoding. If the container doesn't say how long it is (a live recording often doesn't), only `max_megabytes` bounds it.

**There is no optional version.** A server either doesn't use selfie-pose videos or requires one of every profile, so with
`enabled` a profile without its video is **not complete**: hidden from everyone, and unable to use the deck, until it has
one. Turning it on for a server that already has profiles hides each one that has no video yet. A client records
with the camera and sends what it recorded as it is: the API can't tell a live recording from a file, so a client that
cares (the web client does) records inside the app rather than offering the gallery.

## A name is set once

`name` is set when the profile is first created and **can never be changed**. A `PUT` or `PATCH` that gives a different
name (capitals count; surrounding spaces don't) is a **409** `{"detail": "name_locked"}`, and nothing in that request is
applied. Sending the name you already have is fine, so a `PUT` replaces everything else by sending it again. The only way to
another name is to delete the account.

A client should say so before a person first saves their name.

## What a server can require (`profile` in `GET /server`)

- **Description:** `enabled`, `required`, `min_length`, `max_length`.
- **Photos:** `enabled`, `min`, `max`, `max_megabytes`. JPEG, PNG or WebP, recognised from the bytes. **Metadata (EXIF,
  XMP, comments) is removed before storing**, so a photo can't leak a location. Photos are served only to their owner,
  to people who can see that owner, and to matches.
- **Selfie-pose video:** `enabled` (which makes it required of everyone), `seconds` (how long the video is), `timeout_seconds` (how long from being
  given a pose to finish uploading; 600 by default), `max_megabytes`. Off by default. The poses themselves are not published. See above.
- **Social links:** `min` (**at least 1**: they are how matches reach each other), `max`, `platforms`, `required`
  platforms, and `show_before_match` (default off: links appear only on a match).
- **Questions** (`prompts`): server-defined questions or sentence stems ("A perfect Sunday is..."), answered in
  words. `must_answer` names questions everyone answers; `min_answers` is how many in total (the named ones count).
  `PATCH` replaces *all* your answers.
- **Multiple-choice prompts** (`choices`): see below.

Requirements are enforced when a profile is created or edited (422, saying which).

## Multiple-choice prompts

Gender, pronouns, what you're looking for, whether you smoke: nothing is built in. A server lists prompts:

```json
{ "id": "gender", "text": "Gender", "options": ["woman", "man", "non-binary"], "show_to": true, "filter": true,
  "multiple": false, "required": false }
```

- Options are the server's own words, compared ignoring capitals and stored as the server spells them.
- **Optional means you may decline**: leave the prompt out. So don't add "prefer not to say". `required` prompts must be
  answered, which excludes anyone the options don't describe, so require with options broad enough for the community.
- `unspecified` is reserved.

### Choosing who you're shown to, and whom you see

`show_to` and `filter` are declared per prompt, up front. A person sets `shown_to` (who may see them) and `filters`
(whom they see) as `[{prompt_id, values}]` on their profile.

- Within one prompt any listed value is enough; across prompts every rule must pass; empty means no rule.
- **Rules are mutual.** If you hide from a group, that group is hidden from you; if you filter someone out, you vanish
  from their deck. Nobody is shown someone who can't see them.
- You must have answered a prompt yourself to use it in a rule, and clearing such an answer is a 422 until the rule goes.
- `unspecified` in a rule means people who didn't answer, and only on optional prompts.
- A rule on a prompt the server no longer allows is ignored; a rule naming a dropped option matches no one.
- Rules are private: only on your own `GET /me`.
