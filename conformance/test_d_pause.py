"""Taking a break: a person stops being found and has no dating pool of their own, and the server says how long the break must
last. A break can't be ended before that, so the test that pauses and resumes someone needs a server whose minimum is 0 (a
server with a longer one can't be put back as it was, so those tests skip rather than leave an account paused)."""

import pytest


def test_the_minimum_break_is_published(info):
    pause = info["profile"]["pause"]
    assert set(pause) == {"min_hours"} and isinstance(pause["min_hours"], int) and 0 <= pause["min_hours"] <= 24 * 90


def test_resuming_when_you_are_not_paused_changes_nothing(people):
    person = people[-1]
    assert person.me()["paused"] is False and person.me()["resume_at"] is None
    r = person.patch("/me/profile", json={"paused": False})
    assert r.status_code == 200 and r.json()["paused"] is False


def test_a_paused_person_is_in_nobodys_dating_pool_and_has_none_of_their_own(people, info):
    if info["profile"]["pause"]["min_hours"] > 0:
        pytest.skip("this server's break lasts at least that long, so a paused account could not be put back")
    person, others = people[-1], people[:-1]
    r = person.patch("/me/profile", json={"paused": True})
    assert r.status_code == 200 and r.json()["paused"] is True and r.json()["resume_at"] is not None
    try:
        me = person.me()
        assert me["paused"] is True and me["complete"] is True  # a break is not an incomplete profile
        own = person.get("/dating-pool")
        assert own.status_code == 403 and own.json()["detail"] == "paused" and "resume_at" in own.json()
        for other in others:
            pool = other.get("/dating-pool")
            if pool.status_code == 200:  # (a person with nobody left to decide on has an empty one; some may be used up)
                assert person.id not in [card["id"] for card in pool.json()]
        assert person.get("/admirers").status_code == 200  # admirers and matches carry on
        assert person.get("/matches").status_code == 200
    finally:
        back = person.patch("/me/profile", json={"paused": False})
        assert back.status_code == 200 and back.json()["paused"] is False and back.json()["resume_at"] is None
