"""Likes you: the people who have liked you and whom you haven't decided on. They work like the dating pool: a random batch of
`likes_you.size` (its own setting, not the dating pool's), stable (the same people in the same order) until every one is decided
on. Likes and rejects are permanent, so every test takes fresh pairs."""

import pytest


def like(person, other, emoji="❤️"):
    return person.post("/like", json={"profile_id": other.id, "like": {"emoji": emoji}})


def reject(person, other):
    return person.post("/reject", json={"profile_id": other.id})


def likes_you(person) -> list[dict]:
    r = person.get("/likes-you")
    assert r.status_code == 200, r.text
    return r.json()


def likes_you_ids(person) -> list[str]:
    return [a["profile_id"] for a in likes_you(person)]


def dating_pool_ids(person) -> list[str]:
    return person.get("/dating-pool").json()


def clear(person, people, pairs) -> None:
    """Decide on everyone who is waiting, so a test starts from nobody: an earlier test's one-sided like is on the list too."""
    by_id = {p.id: p for p in people}
    for _ in range(25):
        batch = likes_you(person)
        if not batch:
            return
        for entry in batch:
            other = by_id[entry["profile_id"]]
            pairs.use(person, other)
            assert reject(person, other).status_code == 204
    pytest.fail("likes you never ran out")


def test_likes_you_needs_a_login(api):
    assert api.http.get("/likes-you").status_code == 401


def test_someone_who_likes_you_is_in_likes_you_with_their_emoji_and_not_in_your_dating_pool(people, pairs):
    a, b = pairs.fresh()
    clear(b, people, pairs)
    assert like(a, b, "😘").status_code == 200
    [entry] = likes_you(b)
    assert set(entry) == {"profile_id", "like"}
    assert entry["like"] == {"emoji": "😘"}
    assert entry["profile_id"] == a.id
    profile = b.get(f"/profiles/{a.id}").json()  # who they are is read from their profile
    assert set(profile) == {"id", "name", "description", "answers", "choices", "photos", "selfie_pose"}  # a card
    assert b.email not in str(entry) and a.email not in str(entry) and a.email not in str(profile)
    assert a.id not in dating_pool_ids(b)  # nobody is in two places
    assert b.id not in likes_you_ids(a)  # and you aren't on the list of the person who is on yours


def test_liking_back_is_a_match_and_they_leave_likes_you(people, pairs):
    a, b = pairs.fresh()
    clear(b, people, pairs)
    like(a, b)
    assert likes_you_ids(b) == [a.id]
    result = like(b, a)
    assert result.status_code == 200 and result.json()["matched"] is True
    assert likes_you_ids(b) == [] and b.id not in likes_you_ids(a)
    assert a.id in {m["profile_id"] for m in b.get("/matches").json()}


def test_rejecting_someone_who_likes_you_removes_them_for_good(people, pairs):
    a, b = pairs.fresh()
    clear(b, people, pairs)
    like(a, b)
    assert reject(b, a).status_code == 204
    assert likes_you(b) == []
    assert a.id not in dating_pool_ids(b)


def test_someone_who_likes_you_and_then_rejects_you_drops_out(people, pairs):
    a, b = pairs.fresh()
    clear(b, people, pairs)
    like(a, b)
    assert likes_you_ids(b) == [a.id]
    assert reject(a, b).status_code == 204
    assert likes_you(b) == []


def test_a_batch_is_the_likes_you_size_stable_and_the_next_comes_only_when_it_is_all_decided(people, pairs, info):
    size = info["likes_you"]["size"]  # not the dating pool's size
    b = max(people, key=lambda p: len(pairs.partners(p)))
    others = pairs.partners(b)
    if len(others) < size + 1:
        pytest.skip(f"needs {size + 1} accounts with an unused pair with one person: give the suite more accounts, or a fresh server")
    clear(b, people, pairs)
    others = pairs.partners(b)[: size + 1]
    for other in others:
        pairs.use(b, other)
        assert like(other, b, "🔥").status_code == 200
    first = likes_you_ids(b)
    # One more person liked than a batch holds, so a batch is full, and which one waits is the server's random pick.
    assert len(first) == size and len(set(first)) == size and set(first) <= {o.id for o in others}
    for _ in range(5):
        assert likes_you_ids(b) == first  # the same people in the same order, however often you ask
    by_id = {o.id: o for o in others}
    for n, member in enumerate(first):
        if n % 2 == 0:
            assert like(b, by_id[member]).json()["matched"] is True
        else:
            assert reject(b, by_id[member]).status_code == 204
        remaining = first[n + 1 :]
        if remaining:
            assert likes_you_ids(b) == remaining, "deciding on one leaves the others as they were, and nobody new comes yet"
    left = {o.id for o in others} - set(first)
    assert likes_you_ids(b) == list(left), "the batch is decided: now a new one, which can only be the one who waited"
