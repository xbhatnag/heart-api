"""The selfie-pose video: a timed, final recording of someone holding a pose the server picked.

A server that doesn't use it skips this file. One that does **requires it of everyone**, so every account in the pool has to
make its video to be complete, and the pool's setup (see `make_selfie` in conftest) is the first thing that does it. The
steps of the first account are checked as they happen: `observed` holds what the server said at each, and the tests below
assert on that. Everything after is checked on accounts that already have their video. The expiry of a pose, which needs a
clock, is covered by the server's own tests.
"""

import pytest

from conftest import SECRET, mp4


@pytest.fixture(scope="module")
def rule(info) -> dict:
    rule = info["profile"]["selfie_pose"]
    if not rule["enabled"]:
        pytest.skip("this server doesn't use selfie-pose videos")
    return rule


@pytest.fixture(scope="module")
def observed(api, people, rule) -> dict:
    if not api.selfie_observed:
        pytest.skip("these accounts already had their selfie-pose videos (the server wasn't fresh)")
    return api.selfie_observed


def video(rule, **kw):
    return {"file": ("selfie.mp4", mp4(rule["seconds"], **kw), "video/mp4")}


def test_the_published_settings_leave_out_the_poses_and_there_is_no_optional_version(rule):
    assert set(rule) == {"enabled", "seconds", "timeout_seconds", "max_megabytes"}


def test_an_upload_has_to_follow_a_request_for_a_pose(observed):
    first = observed["upload_before_a_pose"]
    assert first["status"] == 409 and first["json"] == {"detail": "pose_not_requested"}


def test_a_pose_is_given_with_the_time_and_length_and_is_the_same_when_asked_again(observed, rule):
    given = observed["given"]
    assert given["status"] == 200
    assert given["json"]["pose"].strip() and given["json"]["seconds"] == rule["seconds"] and given["json"]["expires_at"]
    assert observed["given_again"]["json"] == given["json"]  # asking is no way to draw another


def test_what_is_not_a_video_of_the_right_length_is_refused_and_does_not_use_up_the_pose(observed):
    assert observed["not_a_video"]["status"] == 415
    assert observed["wrong_length"]["status"] == 422
    assert observed["given_after_refusals"]["json"] == observed["given"]["json"]
    assert observed["me_before"] is None  # nothing was kept


def test_the_video_is_kept_with_the_pose_the_server_gave_and_has_no_metadata(observed):
    kept = observed["kept"]["json"]
    assert kept["pose"] == observed["given"]["json"]["pose"] and kept["recorded_at"] and set(kept) == {"pose", "recorded_at"}
    after = observed["me_after"]
    assert after["selfie_pose"] == kept
    served = observed["served"]
    assert served["status"] == 200 and served["type"] == "video/mp4"
    assert SECRET not in served["bytes"]
    assert served["bytes"][4:8] == b"ftyp"  # still the video that was recorded


def test_the_video_is_part_of_being_in_discovery_for_everyone(people, rule):
    for person in people:
        assert person.me()["selfie_pose"]
        assert person.get("/discovery").json()["paused"] is False  # they could not have resumed without it


def test_it_is_final(people, rule):
    person = people[0]
    before = person.me()["selfie_pose"]
    r = person.post("/me/selfie-pose/challenge")
    assert r.status_code == 409 and r.json() == {"detail": "selfie_pose_set"}
    r = person.post("/me/selfie-pose", files=video(rule))
    assert r.status_code == 409 and r.json() == {"detail": "selfie_pose_set"}
    assert person.delete("/me/selfie-pose").status_code in (404, 405)  # there is no way to take it back
    assert person.put("/me/selfie-pose", files=video(rule)).status_code in (404, 405)  # or to replace it
    assert person.me()["selfie_pose"] == before


def test_everyone_who_can_see_a_profile_sees_its_video_and_the_pose(api, pairs, people, rule):
    owner = people[0]
    viewer = next((q for q in pairs.partners(owner)), None)
    if viewer is None:
        pytest.skip("no unused pair of accounts left")
    pairs.use(owner, viewer)
    url = f"/selfie-poses/{owner.id}"
    # The viewer can read only people they have been given: the owner reacts to the viewer, who now has an admirer.
    assert owner.post("/react", json={"profile_id": viewer.id, "reaction": {"emoji": "❤️"}}).status_code == 200
    assert viewer.get(url).status_code == 200
    assert api.http.get(url).status_code == 401  # but it needs a login
    profile = viewer.get(f"/profiles/{owner.id}")
    assert profile.status_code == 200 and profile.json()["selfie_pose"] == owner.me()["selfie_pose"]


def test_there_is_no_video_for_a_profile_that_does_not_exist(people, rule):
    assert people[0].get("/selfie-poses/no-such-profile").status_code == 404
