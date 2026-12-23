"""Transparency statistics, where the server publishes them. The rate limiter is not exercised here: tripping one
would block every other test from the same address."""

import pytest

STATS = {"profiles", "visible_profiles", "active_7d", "active_30d", "new_profiles_30d", "matches", "matches_30d",
         "rejects_7d", "rejects_30d", "matches_ended_7d", "matches_ended_30d", "suspended", "moderation_actions_7d", "moderation_actions_30d"}


def test_the_statistics_exist_exactly_when_the_server_says_so(api, info):
    r = api.http.get("/transparency")  # no login
    assert (r.status_code == 200) == info["transparency"]["enabled"]
    if not info["transparency"]["enabled"]:
        assert r.status_code == 404


def stats(api, info):
    if not info["transparency"]["enabled"]:
        pytest.skip("this server publishes no statistics")
    return api.http.get("/transparency").json()


def test_every_number_is_rounded_down_to_the_published_width(api, info):
    data = stats(api, info)
    width = info["transparency"]["round_to"]
    assert data["round_to"] == width
    for name in STATS:
        count = data[name]
        assert type(count) is int and count >= 0
        if width is not None:
            assert count % width == 0 and width >= 5  # a multiple of the width: the count is in [count, count + width)


def test_the_pool_is_counted(api, info, people):
    data = stats(api, info)
    width = data["round_to"] or 1  # a count of c is published as c rounded down to a multiple of the width
    assert data["profiles"] + width > len(people) - 1  # every account in the pool has a profile (so the count is at least that)
    assert data["visible_profiles"] + width >= 1


def test_rate_limit_statistics_are_about_the_actions_a_server_can_limit(api, info):
    data = stats(api, info)
    assert set(data["rate_limits"]) <= {"login", "signup", "upload", "like", "email_code", "password_reset"}
    for entry in data["rate_limits"].values():
        assert set(entry) == {"tripped_7d", "tripped_30d", "in_cooldown"}


def test_nothing_in_the_statistics_is_about_one_person(api, info, people):
    text = str(stats(api, info))
    for person in people:
        assert person.id not in text and person.email not in text
