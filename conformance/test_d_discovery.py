"""The dating pool, likes, matches, and rejecting. Likes and rejects are permanent, so each test that needs two
people with nothing between them takes a fresh pair."""

import json

import pytest

from conftest import jpeg


HEART = "❤️"


def like(person, other, **body):
    """A like, which is ❤️ unless a test says otherwise (a like is always an emoji)."""
    return person.post("/like", json={"profile_id": other.id, "emoji": HEART, **body})


def reject(person, other):
    return person.post("/reject", json={"profile_id": other.id})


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


# ---- likes and matches -----------------------------------------------------------------------------------------


def test_a_one_sided_like_is_private_and_a_mutual_one_is_a_match_that_gives_the_first_liker_s_socials_to_the_second(pairs):
    a, b = pairs.fresh()
    first = like(a, b)
    assert first.status_code == 200 and first.json() == {"matched": False, "match": None, "socials": None}
    assert a.id not in {m["profile_id"] for m in b.get("/matches").json()}  # not a match yet
    assert all(set(c) == {"id", "name", "description", "answers", "choices", "photos", "selfie_pose"} for c in cards(b))  # no marker of who liked whom
    second = like(b, a)
    assert second.status_code == 200 and second.json()["matched"] is True
    match = second.json()["match"]
    assert match["profile_id"] == a.id and match["liked_first"] is False
    assert second.json()["socials"] == a.get("/socials").json()  # hers, because she liked first, given to him in this response
    mine = {m["profile_id"]: m for m in a.get("/matches").json()}
    assert b.id in mine and mine[b.id]["liked_first"] is True and mine[b.id]["id"] == match["id"]
    assert "socials" not in mine[b.id]  # she is given none of his
    assert b.get(f"/profiles/{a.id}").json()["name"]  # and who they are is read from their profile


def test_socials_are_given_once_and_nowhere_else(pairs):
    a, b = pairs.fresh()
    assert like(a, b).json()["socials"] is None  # the one who likes first is never matched by it
    assert like(b, a).json()["socials"]
    for who, other in ((b, a), (a, b)):  # the one who was given them can't ask again, nor can the one who shared them
        again = like(who, other)
        assert again.status_code == 409 and "socials" not in again.json()
    for person in (a, b):
        assert all("socials" not in m for m in person.get("/matches").json())  # the record holds no links, for either of them


def test_a_like_is_made_once_so_there_is_never_a_second_match(pairs):
    a, b = pairs.fresh()
    like(a, b)
    like(b, a)
    assert like(a, b).status_code == 409 and like(b, a).status_code == 409
    assert len([m for m in a.get("/matches").json() if m["profile_id"] == b.id]) == 1


def test_a_person_you_liked_leaves_your_dating_pool_but_you_stay_in_theirs(pairs):
    a, b = pairs.fresh()
    like(a, b)
    for _ in range(20):  # the dating pool is a random sample, so look many times: they must never come back
        assert b.id not in dating_pool(a)


def test_you_cannot_like_yourself_or_an_id_that_does_not_exist(people):
    assert like(people[0], people[0]).status_code == 404
    assert people[0].post("/like", json={"profile_id": "no-such-profile", "emoji": HEART}).status_code == 404


def test_liking_needs_a_login(api, people):
    assert api.http.post("/like", json={"profile_id": people[0].id, "emoji": HEART}).status_code == 401


def test_there_is_no_likes_route_any_more(people):
    assert people[0].post("/likes", json={"profile_id": people[1].id, "emoji": HEART}).status_code in (404, 405)
    assert people[0].post("/yup", json={"profile_id": people[1].id, "emoji": HEART}).status_code in (404, 405)


# ---- the emoji ----------------------------------------------------------------------------------------------------------


def test_the_server_publishes_nothing_about_which_emoji_a_like_may_carry(info):
    assert "interactions" not in info and '"likes"' not in json.dumps(info) and "emoji" not in json.dumps(info)  # the client decides


def test_a_like_must_name_an_emoji(pairs):
    a, b = pairs.fresh()
    assert a.post("/like", json={"profile_id": b.id}).status_code == 422  # no default: a like is an emoji
    assert like(a, b, emoji=None).status_code == 422


def test_a_like_must_be_exactly_one_emoji(pairs):
    a, b = pairs.fresh()
    for bad in ("hi", "🔥🔥", "", " 🔥"):
        assert like(a, b, emoji=bad).status_code == 422


def test_any_single_emoji_will_do(pairs):
    a, b = pairs.fresh()
    assert like(a, b, emoji="🦄").status_code == 200  # no list to be on


def test_the_first_like_stands_and_it_shows_on_a_match_as_data(pairs):
    a, b = pairs.fresh()
    assert like(a, b, emoji="🔥").status_code == 200
    assert like(a, b, emoji="🔥").status_code == 409  # a like is made once: the same again, or another emoji, is refused
    assert like(a, b, emoji="😂").status_code == 409
    match = like(b, a, emoji="👨‍👩‍👧").json()["match"]  # a family is one emoji
    assert match["their_emoji"] == "🔥"
    assert match["your_emoji"] == "👨‍👩‍👧"  # only an emoji: nothing about a part of a profile


def test_a_like_cannot_be_about_a_part_of_a_profile(pairs):
    """There is no liking a photo or an answer: a like is about the person."""
    a, b = pairs.fresh()
    photo = b.me()["photos"][0]["id"] if b.me()["photos"] else "no-photo"
    for target in ({"kind": "photo", "id": photo}, {"kind": "answer", "id": "anything"}):
        assert like(a, b, target=target).status_code == 422


# ---- rejecting ------------------------------------------------------------------------------------------------------------


def test_rejecting_a_match_ends_it_for_both_and_they_never_meet_again(pairs):
    a, b = pairs.fresh()
    like(a, b)
    like(b, a)
    assert reject(a, b).status_code == 204
    for person, other in ((a, b), (b, a)):
        assert other.id not in {m["profile_id"] for m in person.get("/matches").json()}
        assert like(person, other).status_code == 404
        assert person.get(f"/profiles/{other.id}").status_code == 404  # they are not readable any more either
        for _ in range(10):
            assert other.id not in dating_pool(person)


def test_rejecting_twice_is_a_404_because_they_are_gone_from_your_view(pairs):
    a, b = pairs.fresh()
    assert reject(a, b).status_code == 204
    assert reject(a, b).status_code == 404
    assert reject(b, a).status_code == 404  # the pair is closed for both of them


def test_rejecting_someone_who_liked_you_leaves_their_like_dead(pairs):
    a, b = pairs.fresh()
    like(b, a)
    assert reject(a, b).status_code == 204
    assert like(a, b).status_code == 404
    assert b.id not in {m["profile_id"] for m in a.get("/matches").json()}


def test_you_can_reject_someone_you_already_liked(pairs):
    a, b = pairs.fresh()
    like(a, b)
    assert reject(a, b).status_code == 204
    assert like(b, a).status_code == 404


def test_rejecting_does_not_reveal_which_ids_exist(people):
    a = people[0]
    for target in ("no-such-profile", a.id):  # nobody, and yourself
        r = a.post("/reject", json={"profile_id": target})
        assert r.status_code == 404 and r.json() == {"detail": "not found"}


def test_rejecting_needs_a_login(api, people):
    assert api.http.post("/reject", json={"profile_id": people[0].id}).status_code == 401


def test_rejecting_names_who(people):
    assert people[0].post("/reject", json={}).status_code == 422


def test_there_are_no_separate_pass_unmatch_or_block_routes(api, people):
    for method, path in (("post", "/passes"), ("delete", f"/matches/x"), ("put", f"/blocks/{people[0].id}"), ("post", "/swipe/passes"), ("put", f"/hidden/{people[1].id}"), ("post", "/nope")):
        assert getattr(people[0], method)(path).status_code in (404, 405)


# ---- finishing a dating pool (this decides on people, so it goes last) -----------------------------------------------------------


def test_a_dating_pool_is_finished_before_the_next_one_comes(people, pairs, info):
    """Like and reject are the only ways out of a dating pool. Each takes one person out and leaves the rest as they were; nothing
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
            assert like(person, other).status_code == 200
        else:
            assert reject(person, other).status_code == 204
        remaining.remove(member)
        if remaining:
            assert ids(person) == remaining, "deciding on one person must leave everyone else in the dating pool, in order"
    new = ids(person)  # the last one is decided: the next dating pool is drawn now
    assert not set(new) & set(first), "someone already decided on came back"
    assert len(new) <= info["dating_pool"]["size"]
    assert ids(person) == new, "and the new dating pool is kept, like any other"
