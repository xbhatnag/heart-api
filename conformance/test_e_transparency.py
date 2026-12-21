"""Transparency statistics, where the server publishes them. The rate limiter is not exercised here: tripping one
would block every other test from the same address."""

import pytest

STATS = {"profiles", "visible_profiles", "active_7d", "active_30d", "new_profiles_30d", "matches", "matches_30d",
         "hides_7d", "hides_30d", "matches_ended_7d", "matches_ended_30d", "suspended", "admin_actions_7d", "admin_actions_30d"}


def test_the_statistics_exist_exactly_when_the_server_says_so(api, info):
    r = api.http.get("/transparency")  # no login
    assert (r.status_code == 200) == info["transparency"]["enabled"]
    if not info["transparency"]["enabled"]:
        assert r.status_code == 404


def stats(api, info):
    if not info["transparency"]["enabled"]:
        pytest.skip("this server publishes no statistics")
    return api.http.get("/transparency").json()


def test_every_number_is_a_range_of_the_published_width(api, info):
    data = stats(api, info)
    width = info["transparency"]["round_to"]
    assert data["round_to"] == width
    for name in STATS:
        stat = data[name]
        assert set(stat) == {"at_least", "fewer_than"}
        if width is None:
            assert stat["fewer_than"] == stat["at_least"] + 1  # exact: a range one wide
        else:
            assert stat["at_least"] % width == 0 and stat["fewer_than"] == stat["at_least"] + width
            assert width >= 5


def test_the_pool_is_counted(api, info, people):
    data = stats(api, info)
    assert data["profiles"]["fewer_than"] > len(people) - 1  # every account in the pool has a profile
    assert data["visible_profiles"]["fewer_than"] >= 1


def test_rate_limit_statistics_cover_the_actions_the_server_limits(api, info):
    data = stats(api, info)
    limited = {a for a, rule in info["rate_limits"].items() if rule is not None}
    assert set(data["rate_limits"]) == limited
    for entry in data["rate_limits"].values():
        assert set(entry) == {"tripped_7d", "tripped_30d", "in_cooldown"}


def test_nothing_in_the_statistics_is_about_one_person(api, info, people):
    text = str(stats(api, info))
    for person in people:
        assert person.id not in text and person.email not in text
