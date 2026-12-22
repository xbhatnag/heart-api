"""Discovery, and breaks from it: a paused person is not found and has no dating pool of their own, and the server says how
long a break they choose must last. Every account starts paused, and the server pauses anyone whose profile stops meeting
its rules, but those have to be set up with a server of one's own (see heart-server's tests); here the accounts are all in
discovery already, which the pool's setup (see conftest) did by resuming each.

A break can't be ended before the server's minimum, so the test that pauses and resumes someone needs a server whose minimum
is 0 (a server with a longer one can't be put back as it was, so that test skips rather than leave an account paused)."""

import pytest


def test_the_minimum_break_is_published(info):
    pause = info["profile"]["pause"]
    assert set(pause) == {"min_hours"} and isinstance(pause["min_hours"], int) and 0 <= pause["min_hours"] <= 24 * 90


def test_discovery_says_whether_you_are_in_it(people):
    now = people[-1].get("/discovery")
    assert now.status_code == 200 and now.json() == {"paused": False, "resume_at": None}


def test_discovery_needs_a_login(api):
    for method, path in (("get", "/discovery"), ("post", "/discovery/pause"), ("post", "/discovery/resume")):
        assert getattr(api.http, method)(path).status_code == 401


def test_resuming_when_you_are_not_paused_changes_nothing(people):
    r = people[-1].post("/discovery/resume")
    assert r.status_code == 200 and r.json() == {"paused": False, "resume_at": None}


def test_a_paused_person_is_in_nobodys_dating_pool_and_has_none_of_their_own(people, info):
    if info["profile"]["pause"]["min_hours"] > 0:
        pytest.skip("this server's break lasts at least that long, so a paused account could not be put back")
    person, others = people[-1], people[:-1]
    r = person.post("/discovery/pause")
    assert r.status_code == 200 and r.json()["paused"] is True and r.json()["resume_at"] is not None
    try:
        assert person.get("/discovery").json()["paused"] is True
        own = person.get("/dating-pool")
        assert own.status_code == 403 and own.json()["detail"] == "paused" and "resume_at" in own.json()
        for other in others:
            pool = other.get("/dating-pool")
            if pool.status_code == 200:  # (a person with nobody left to decide on has an empty one; some may be used up)
                assert person.id not in [card["id"] for card in pool.json()]
        assert person.get("/admirers").status_code == 200  # admirers and matches carry on
        assert person.get("/matches").status_code == 200
        assert person.post("/discovery/pause").json()["paused"] is True  # pausing again changes nothing
    finally:
        back = person.post("/discovery/resume")
        assert back.status_code == 200 and back.json() == {"paused": False, "resume_at": None}
