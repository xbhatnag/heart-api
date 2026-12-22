"""The dating pool, reactions, matches, and hiding. Reactions and hides are permanent, so each test that needs two
people with nothing between them takes a fresh pair."""

import json

import pytest

from conftest import jpeg


HEART = {"emoji": "❤️"}


def react(person, other, **body):
    """A reaction, which is ❤️ unless a test says otherwise (a reaction is always an emoji)."""
    return person.post("/react", json={"profile_id": other.id, "reaction": HEART, **body})


def hide(person, other):
    return person.post("/hide", json={"profile_id": other.id})


def dating_pool(person) -> list[str]:
    """Who is in the dating pool: ids only. Each is read from `GET /profiles/{id}` (see `cards`)."""
    r = person.get("/dating-pool")
    assert r.status_code == 200, r.text
    assert all(isinstance(member, str) for member in r.json())
    return r.json()


def cards(person) -> list[dict]:
    """The dating pool, read as profiles."""
    out = []
    for member in dating_pool(person):
        r = person.get(f"/profiles/{member}")
        assert r.status_code == 200, r.text
        out.append(r.json())
    return out


# ---- the dating pool (these use nobody up) -------------------------------------------------------------------------------


def test_the_dating_pool_is_other_people_and_never_more_than_the_servers_size(people, info):
    for person in people[:3]:
        members = dating_pool(person)
        assert len(members) <= info["dating_pool"]["size"]
        assert person.id not in members
        assert len(set(members)) == len(members)


def test_a_client_cannot_ask_for_more_cards(people, info):
    r = people[0].get("/dating-pool", params={"limit": 50, "size": 50, "page_size": 50})
    assert r.status_code == 200 and len(r.json()) <= info["dating_pool"]["size"]


def test_a_profile_has_no_account_details(people):
    profiles = cards(people[0])
    if not profiles:
        pytest.skip("the dating pool is empty (every pair is used up)")
    for card in profiles:
        assert set(card) == {"id", "name", "description", "answers", "choices", "photos", "selfie_pose"}
    assert people[0].email not in str(profiles)


def test_social_links_are_never_on_a_profile_only_on_a_match(people):
    profiles = cards(people[0])
    if not profiles:
        pytest.skip("the dating pool is empty")
    assert all("socials" not in card for card in profiles)


def test_the_dating_pool_needs_a_login(api, people):
    assert api.http.get("/dating-pool").status_code == 401


def ids(person) -> list[str]:
    return dating_pool(person)


def test_the_dating_pool_is_the_same_people_in_the_same_order_every_time_you_ask(people):
    person = max(people, key=lambda p: len(dating_pool(p)))
    first = ids(person)
    if not first:
        pytest.skip("every dating pool is empty (every pair is used up)")
    for _ in range(5):
        assert ids(person) == first  # asking again doesn't bring other people


def test_the_dating_pool_is_the_same_in_another_session(api, people):
    person = max(people, key=lambda p: len(dating_pool(p)))
    first = ids(person)
    if not first:
        pytest.skip("every dating pool is empty")
    other = api.http.post("/sessions", json={"email": person.email, "password": person.password}).json()["token"]
    again = api.http.get("/dating-pool", headers={"Authorization": f"Bearer {other}"})
    assert again.json() == first  # it belongs to the person, not to the session


def test_two_people_have_their_own_dating_pools(people):
    a, b = people[0], people[1]
    assert ids(a) == ids(a) and ids(b) == ids(b)
    assert a.id not in ids(a) and b.id not in ids(b)


# ---- reactions and matches -----------------------------------------------------------------------------------------


def test_a_one_sided_reaction_is_private_and_a_mutual_one_is_a_match_with_socials(pairs):
    a, b = pairs.fresh()
    first = react(a, b)
    assert first.status_code == 200 and first.json() == {"matched": False, "match": None}
    assert a.id not in {m["profile_id"] for m in b.get("/matches").json()}  # not a match yet
    assert all(set(c) == {"id", "name", "description", "answers", "choices", "photos", "selfie_pose"} for c in cards(b))  # no marker of who reacted to whom
    second = react(b, a)
    assert second.status_code == 200 and second.json()["matched"] is True
    match = second.json()["match"]
    assert match["profile_id"] == a.id and match["socials"]
    mine = {m["profile_id"]: m for m in a.get("/matches").json()}
    assert b.id in mine and mine[b.id]["socials"] and mine[b.id]["id"] == match["id"]
    assert b.get(f"/profiles/{a.id}").json()["name"]  # and who they are is read from their profile


def test_repeating_a_reaction_is_harmless_and_does_not_double_the_match(pairs):
    a, b = pairs.fresh()
    react(a, b)
    react(b, a)
    again = react(a, b)
    assert again.status_code == 200 and again.json()["matched"] is True
    assert len([m for m in a.get("/matches").json() if m["profile_id"] == b.id]) == 1


def test_a_person_you_reacted_to_leaves_your_dating_pool_but_you_stay_in_theirs(pairs):
    a, b = pairs.fresh()
    react(a, b)
    for _ in range(20):  # the dating pool is a random sample, so look many times: they must never come back
        assert b.id not in dating_pool(a)


def test_you_cannot_react_to_yourself_or_an_id_that_does_not_exist(people):
    assert react(people[0], people[0]).status_code == 404
    assert people[0].post("/react", json={"profile_id": "no-such-profile", "reaction": HEART}).status_code == 404


def test_reacting_needs_a_login(api, people):
    assert api.http.post("/react", json={"profile_id": people[0].id, "reaction": HEART}).status_code == 401


def test_there_is_no_likes_route_any_more(people):
    assert people[0].post("/likes", json={"profile_id": people[1].id, "reaction": HEART}).status_code in (404, 405)
    assert people[0].post("/yup", json={"profile_id": people[1].id, "reaction": HEART}).status_code in (404, 405)


# ---- the emoji ----------------------------------------------------------------------------------------------------------


def test_the_server_publishes_nothing_about_which_emoji_a_reaction_may_carry(info):
    assert "interactions" not in info and "reactions" not in json.dumps(info)  # the client decides


def test_a_reaction_must_name_an_emoji(pairs):
    a, b = pairs.fresh()
    assert a.post("/react", json={"profile_id": b.id}).status_code == 422  # no default: a reaction is an emoji
    assert react(a, b, reaction={}).status_code == 422


def test_a_reaction_must_be_exactly_one_emoji(pairs):
    a, b = pairs.fresh()
    for bad in ("hi", "🔥🔥", "", " 🔥"):
        assert react(a, b, reaction={"emoji": bad}).status_code == 422


def test_any_single_emoji_will_do(pairs):
    a, b = pairs.fresh()
    assert react(a, b, reaction={"emoji": "🦄"}).status_code == 200  # no list to be on
    assert react(a, b, reaction={"emoji": "🦄"}).status_code == 200  # the same again


def test_the_first_reaction_stands_and_it_shows_on_a_match_as_data(pairs):
    a, b = pairs.fresh()
    assert react(a, b, reaction={"emoji": "🔥"}).status_code == 200
    assert react(a, b, reaction={"emoji": "🔥"}).status_code == 200  # the same again
    assert react(a, b, reaction={"emoji": "😂"}).status_code == 409
    match = react(b, a, reaction={"emoji": "👨‍👩‍👧"}).json()["match"]  # a family is one emoji
    assert match["their_reaction"] == {"emoji": "🔥"}
    assert match["your_reaction"] == {"emoji": "👨‍👩‍👧"}  # only an emoji: nothing about a part of a profile


def test_a_reaction_cannot_be_about_a_part_of_a_profile(pairs):
    """There is no reacting to a photo or an answer: a reaction is about the person."""
    a, b = pairs.fresh()
    photo = b.me()["photos"][0]["id"] if b.me()["photos"] else "no-photo"
    for target in ({"kind": "photo", "id": photo}, {"kind": "answer", "id": "anything"}):
        assert react(a, b, reaction={"emoji": "❤️", "target": target}).status_code == 422


# ---- hiding ------------------------------------------------------------------------------------------------------------


def test_hiding_a_match_ends_it_for_both_and_they_never_meet_again(pairs):
    a, b = pairs.fresh()
    react(a, b)
    react(b, a)
    assert hide(a, b).status_code == 204
    for person, other in ((a, b), (b, a)):
        assert other.id not in {m["profile_id"] for m in person.get("/matches").json()}
        assert react(person, other).status_code == 404
        assert person.get(f"/profiles/{other.id}").status_code == 404  # they are not readable any more either
        for _ in range(10):
            assert other.id not in dating_pool(person)


def test_hiding_is_idempotent_and_works_from_either_side(pairs):
    a, b = pairs.fresh()
    assert hide(a, b).status_code == 204
    assert hide(a, b).status_code == 204
    assert hide(b, a).status_code == 204


def test_hiding_someone_who_reacted_to_you_leaves_their_reaction_dead(pairs):
    a, b = pairs.fresh()
    react(b, a)
    assert hide(a, b).status_code == 204
    assert react(a, b).status_code == 404
    assert b.id not in {m["profile_id"] for m in a.get("/matches").json()}


def test_you_can_hide_someone_you_already_reacted_to(pairs):
    a, b = pairs.fresh()
    react(a, b)
    assert hide(a, b).status_code == 204
    assert react(b, a).status_code == 404


def test_hiding_does_not_reveal_which_ids_exist(people):
    a = people[0]
    for target in ("no-such-profile", a.id):  # nobody, and yourself
        r = a.post("/hide", json={"profile_id": target})
        assert r.status_code == 404 and r.json() == {"detail": "not found"}


def test_hiding_needs_a_login(api, people):
    assert api.http.post("/hide", json={"profile_id": people[0].id}).status_code == 401


def test_hiding_names_who(people):
    assert people[0].post("/hide", json={}).status_code == 422


def test_there_are_no_separate_pass_unmatch_or_block_routes(api, people):
    for method, path in (("post", "/passes"), ("delete", f"/matches/x"), ("put", f"/blocks/{people[0].id}"), ("post", "/swipe/passes"), ("put", f"/hidden/{people[1].id}"), ("post", "/nope")):
        assert getattr(people[0], method)(path).status_code in (404, 405)


# ---- finishing a dating pool (this decides on people, so it goes last) -----------------------------------------------------------


def test_a_dating_pool_is_finished_before_the_next_one_comes(people, pairs, info):
    """React and hide are the only ways out of a dating pool. Each takes one person out and leaves the rest as they were; nothing
    new arrives until the last is decided; then the next dating pool comes, and it doesn't include anyone already decided."""
    person = max(people, key=lambda p: len(dating_pool(p)))
    first = ids(person)
    if len(first) < 2:
        pytest.skip("no dating pool with two people in it is left (the pairs are used up): give the suite more accounts, or a fresh server")
    by_id = {p.id: p for p in people}
    remaining = list(first)
    for n, member in enumerate(first):
        other = by_id[member]
        pairs.use(person, other)
        if n % 2 == 0:
            assert react(person, other).status_code == 200
        else:
            assert hide(person, other).status_code == 204
        remaining.remove(member)
        if remaining:
            assert ids(person) == remaining, "deciding on one person must leave everyone else in the dating pool, in order"
    new = ids(person)  # the last one is decided: the next dating pool is drawn now
    assert not set(new) & set(first), "someone already decided on came back"
    assert len(new) <= info["dating_pool"]["size"]
    assert ids(person) == new, "and the new dating pool is kept, like any other"
