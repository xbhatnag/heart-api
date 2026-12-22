"""Admirers: the people who have reacted to you and whom you haven't decided on. They work like the dating pool: a random batch of
`admirers.size` (its own setting, not the dating pool's), stable (the same people in the same order) until every one is decided
on. Reactions and hides are permanent, so every test takes fresh pairs."""

import pytest


def react(person, other, emoji="❤️"):
    return person.post("/react", json={"profile_id": other.id, "reaction": {"emoji": emoji}})


def hide(person, other):
    return person.post("/hide", json={"profile_id": other.id})


def admirers(person) -> list[dict]:
    r = person.get("/admirers")
    assert r.status_code == 200, r.text
    return r.json()


def admirer_ids(person) -> list[str]:
    return [a["profile_id"] for a in admirers(person)]


def dating_pool_ids(person) -> list[str]:
    return person.get("/dating-pool").json()


def clear(person, people, pairs) -> None:
    """Decide on everyone who is waiting, so a test starts from nobody: an earlier test's one-sided reaction is an admirer too."""
    by_id = {p.id: p for p in people}
    for _ in range(25):
        batch = admirers(person)
        if not batch:
            return
        for admirer in batch:
            other = by_id[admirer["profile_id"]]
            pairs.use(person, other)
            assert hide(person, other).status_code == 204
    pytest.fail("admirers never ran out")


def test_admirers_need_a_login(api):
    assert api.http.get("/admirers").status_code == 401


def test_someone_who_reacts_to_you_is_an_admirer_with_their_emoji_and_not_in_your_dating_pool(people, pairs):
    a, b = pairs.fresh()
    clear(b, people, pairs)
    assert react(a, b, "😘").status_code == 200
    [admirer] = admirers(b)
    assert set(admirer) == {"profile_id", "reaction"}
    assert admirer["reaction"] == {"emoji": "😘"}
    assert admirer["profile_id"] == a.id
    profile = b.get(f"/profiles/{a.id}").json()  # who they are is read from their profile
    assert set(profile) == {"id", "name", "description", "answers", "choices", "photos", "selfie_pose"}  # a card
    assert b.email not in str(admirer) and a.email not in str(admirer) and a.email not in str(profile)
    assert a.id not in dating_pool_ids(b)  # nobody is in two places
    assert b.id not in admirer_ids(a)  # and you aren't your admirer's admirer


def test_reacting_back_to_an_admirer_is_a_match_and_they_leave_the_admirers(people, pairs):
    a, b = pairs.fresh()
    clear(b, people, pairs)
    react(a, b)
    assert admirer_ids(b) == [a.id]
    result = react(b, a)
    assert result.status_code == 200 and result.json()["matched"] is True
    assert admirer_ids(b) == [] and b.id not in admirer_ids(a)
    assert a.id in {m["profile_id"] for m in b.get("/matches").json()}


def test_hiding_an_admirer_removes_them_for_good(people, pairs):
    a, b = pairs.fresh()
    clear(b, people, pairs)
    react(a, b)
    assert hide(b, a).status_code == 204
    assert admirers(b) == []
    assert a.id not in dating_pool_ids(b)


def test_an_admirer_who_hides_you_drops_out(people, pairs):
    a, b = pairs.fresh()
    clear(b, people, pairs)
    react(a, b)
    assert admirer_ids(b) == [a.id]
    assert hide(a, b).status_code == 204
    assert admirers(b) == []


def test_a_batch_is_the_admirers_size_stable_and_the_next_comes_only_when_it_is_all_decided(people, pairs, info):
    size = info["admirers"]["size"]  # not the dating pool's size
    b = max(people, key=lambda p: len(pairs.partners(p)))
    others = pairs.partners(b)
    if len(others) < size + 1:
        pytest.skip(f"needs {size + 1} accounts with an unused pair with one person: give the suite more accounts, or a fresh server")
    clear(b, people, pairs)
    others = pairs.partners(b)[: size + 1]
    for other in others:
        pairs.use(b, other)
        assert react(other, b, "🔥").status_code == 200
    first = admirer_ids(b)
    # One more person reacted than a batch holds, so a batch is full, and which one waits is the server's random pick.
    assert len(first) == size and len(set(first)) == size and set(first) <= {o.id for o in others}
    for _ in range(5):
        assert admirer_ids(b) == first  # the same people in the same order, however often you ask
    by_id = {o.id: o for o in others}
    for n, member in enumerate(first):
        if n % 2 == 0:
            assert react(b, by_id[member]).json()["matched"] is True
        else:
            assert hide(b, by_id[member]).status_code == 204
        remaining = first[n + 1 :]
        if remaining:
            assert admirer_ids(b) == remaining, "deciding on one leaves the others as they were, and nobody new comes yet"
    left = {o.id for o in others} - set(first)
    assert admirer_ids(b) == list(left), "the batch is decided: now a new one, which can only be the one who waited"
