"""Reading a profile: `GET /profiles/{id}`. The lists name people by id; this is where they are read, and only the people you
have been given (your dating pool, your admirers, people you reacted to, your matches, and yourself). Reactions are permanent,
so the tests that react take a fresh pair."""

import pytest

CARD = {"id", "name", "description", "answers", "choices", "photos", "selfie_pose"}
HEART = {"emoji": "❤️"}


def react(person, other):
    return person.post("/react", json={"profile_id": other.id, "reaction": HEART})


def test_reading_a_profile_needs_a_login(api, people):
    assert api.http.get(f"/profiles/{people[0].id}").status_code == 401


def test_you_can_read_your_own_and_it_is_a_card_with_no_account_details(people):
    r = people[0].get(f"/profiles/{people[0].id}")
    assert r.status_code == 200 and set(r.json()) == CARD and r.json()["id"] == people[0].id
    assert people[0].email not in r.text and "socials" not in r.json()


def test_everyone_in_your_dating_pool_can_be_read(people):
    person = max(people, key=lambda p: len(p.get("/dating-pool").json()))
    members = person.get("/dating-pool").json()
    if not members:
        pytest.skip("every dating pool is empty (the pairs are used up)")
    for member in members:
        r = person.get(f"/profiles/{member}")
        assert r.status_code == 200 and r.json()["id"] == member and set(r.json()) == CARD


def test_an_id_that_does_not_exist_is_a_404(people):
    assert people[0].get("/profiles/no-such-profile").status_code == 404


def test_someone_who_reacted_to_you_and_someone_you_reacted_to_can_be_read(pairs):
    a, b = pairs.fresh()
    assert react(a, b).status_code == 200
    assert b.get(f"/profiles/{a.id}").status_code == 200  # her admirer
    assert a.get(f"/profiles/{b.id}").status_code == 200  # the person she reacted to


def test_a_match_can_be_read_by_both_but_not_after_one_hides_the_other(pairs):
    a, b = pairs.fresh()
    react(a, b)
    react(b, a)
    assert a.get(f"/profiles/{b.id}").status_code == b.get(f"/profiles/{a.id}").status_code == 200
    assert a.post("/hide", json={"profile_id": b.id}).status_code == 204
    assert a.get(f"/profiles/{b.id}").status_code == b.get(f"/profiles/{a.id}").status_code == 404


def test_a_stranger_who_is_not_in_your_dating_pool_is_a_404_like_nobody_at_all(pairs):
    a, b = pairs.fresh()
    if b.id in a.get("/dating-pool").json():
        pytest.skip("the dating pool holds everyone, so there is no stranger to try")
    r = a.get(f"/profiles/{b.id}")
    assert r.status_code == 404 and r.json() == a.get("/profiles/no-such-profile").json()
