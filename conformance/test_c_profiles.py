"""Profiles and photos: the rules a server publishes are the rules it enforces."""

import pytest

from conftest import SECRET, build_profile, jpeg


def write(person, **changes):
    body = build_profile(person.api.info, 99)
    body.update(changes)
    return person.patch("/profiles/me", json=body)


def test_every_person_in_the_pool_has_a_profile_and_is_in_discovery(people):
    for person in people:
        me = person.me()
        assert me["name"] and person.get("/socials").json()
        assert person.get("/discovery").json()["paused"] is False


def test_your_own_profile_is_the_same_object_everyone_else_reads(people):
    person = people[0]
    me = person.me()
    assert me == person.get(f"/profiles/{me['id']}").json()
    assert not {"email", "socials", "shown_to", "filters"} & set(me)  # social links and preferences are their own resources


def test_a_person_without_a_social_link_is_refused(people):
    r = people[0].put("/socials", json=[])
    assert r.status_code == 422
    assert people[0].get("/socials").json()  # unchanged


def test_patch_changes_only_what_it_names(people, info):
    person = people[0]
    before = person.me()
    socials = person.get("/socials").json()
    r = person.patch("/profiles/me", json={"description": before["description"]})
    assert r.status_code == 200 and r.json()["name"] == before["name"]
    assert r.json() == before and person.get("/socials").json() == socials  # (a profile write leaves the links alone)


def test_preferences_are_their_own_private_resource(people):
    person = people[-1]
    r = person.get("/preferences")
    assert r.status_code == 200 and set(r.json()) == {"shown_to", "filters"}
    before = r.json()
    try:
        r = person.put("/preferences", json={})  # both cleared: no rule
        assert r.status_code == 200 and r.json() == {"shown_to": [], "filters": []}
        assert person.get("/preferences").json() == r.json()
        assert person.patch("/profiles/me", json={"filters": []}).status_code == 422  # (not part of a profile)
    finally:
        person.put("/preferences", json={key: [{"prompt_id": c["prompt_id"], "values": c["values"]} for c in value] for key, value in before.items()})


def test_a_name_cannot_be_changed_once_set(people, info):
    person = people[0]
    before = person.me()
    for r in (person.patch("/profiles/me", json={"name": before["name"] + "x"}), write(person, name=before["name"] + "x")):
        assert r.status_code == 409 and r.json() == {"detail": "name_locked"}
    assert person.me() == before  # nothing in a refused request is applied
    assert person.patch("/profiles/me", json={"name": before["name"]}).status_code == 200  # the same name is fine


def test_the_only_description_settings_are_its_two_lengths(info):
    rule = info["profile"]["description"]
    assert set(rule) == {"min_length", "max_length"}  # always allowed; a minimum above 0 is how a server requires one
    assert 0 <= rule["min_length"] <= rule["max_length"] <= 10000


def test_a_server_with_a_minimum_above_zero_refuses_an_empty_or_a_short_description(people, info):
    rule = info["profile"]["description"]
    if rule["min_length"] == 0:
        pytest.skip("a description is optional here")
    assert people[0].patch("/profiles/me", json={"description": ""}).status_code == 422
    assert people[0].patch("/profiles/me", json={"description": "x" * (rule["min_length"] - 1)}).status_code == 422


def test_a_server_with_no_minimum_lets_a_person_leave_the_description_empty(people, info):
    if info["profile"]["description"]["min_length"] > 0:
        pytest.skip("a description is required here")
    person = people[-1]
    before = person.me()["description"]
    try:
        assert person.patch("/profiles/me", json={"description": ""}).status_code == 200
    finally:
        person.patch("/profiles/me", json={"description": before})


def test_a_description_over_the_servers_maximum_is_refused(people, info):
    rule = info["profile"]["description"]
    assert people[0].patch("/profiles/me", json={"description": "x" * (rule["max_length"] + 1)}).status_code == 422


def test_a_platform_the_server_does_not_define_is_refused(people, info):
    assert "not_a_listed_platform" not in info["profile"]["socials"]["platforms"]
    r = people[0].put("/socials", json=[{"platform": "not_a_listed_platform", "handle": "@x"}])
    assert r.status_code == 422


def test_a_link_on_any_platform_the_server_defines_is_accepted(people, info):
    person = people[-1]
    before = person.get("/socials").json()
    try:
        for platform in info["profile"]["socials"]["platforms"]:
            assert person.put("/socials", json=[{"platform": platform, "handle": "@x"}]).status_code == 200, platform
    finally:
        person.put("/socials", json=before)


def test_an_answer_to_an_unknown_question_is_refused(people, info):
    r = people[0].patch("/profiles/me", json={"answers": [{"question_id": "no-such-question-here", "text": "x"}]})
    assert r.status_code == 422


def test_required_questions_cannot_be_dropped_by_a_patch(people, info):
    prompts = info["profile"]["prompts"]
    if not any(q["min_length"] > 0 for q in prompts["questions"]) and not prompts["min_answers"]:
        pytest.skip("no answers are required here")
    assert people[0].patch("/profiles/me", json={"answers": []}).status_code == 422


def test_each_question_enforces_its_own_length_limits(people, info):
    questions = info["profile"]["prompts"]["questions"]
    if not questions:
        pytest.skip("this server has no questions")
    for q in questions:
        assert 0 <= q["min_length"] <= q["max_length"] <= 2000
        too_long = [{"question_id": q["id"], "text": "x" * (q["max_length"] + 1)}]
        assert people[0].patch("/profiles/me", json={"answers": too_long}).status_code == 422
        if q["min_length"] > 1:
            too_short = [{"question_id": q["id"], "text": "x" * (q["min_length"] - 1)}]
            assert people[0].patch("/profiles/me", json={"answers": too_short}).status_code == 422


def test_an_unknown_choice_prompt_or_option_is_refused(people, info):
    assert people[0].patch("/profiles/me", json={"choices": [{"prompt_id": "no-such-prompt", "values": ["x"]}]}).status_code == 422
    prompts = info["profile"]["choices"]
    if prompts:
        bad = [{"prompt_id": prompts[0]["id"], "values": ["no such option at all"]}]
        assert people[0].patch("/profiles/me", json={"choices": bad}).status_code == 422


def test_a_prompt_takes_between_min_and_max_options(people, info):
    prompts = info["profile"]["choices"]
    if not prompts:
        pytest.skip("this server has no choice prompts")
    for prompt in prompts:
        assert 0 <= prompt["min"] <= prompt["max"] <= len(prompt["options"])
        if prompt["max"] < len(prompt["options"]):  # one more than allowed is refused
            too_many = [{"prompt_id": prompt["id"], "values": prompt["options"][: prompt["max"] + 1]}]
            assert people[0].patch("/profiles/me", json={"choices": too_many}).status_code == 422
        if prompt["min"] > 1:  # one fewer than needed is refused
            too_few = [{"prompt_id": prompt["id"], "values": prompt["options"][: prompt["min"] - 1]}]
            assert people[0].patch("/profiles/me", json={"choices": too_few}).status_code == 422


def test_choices_are_matched_ignoring_capitals_and_kept_as_the_server_spells_them(people, info):
    prompts = [p for p in info["profile"]["choices"] if p["min"] == 0 and p["max"] == 1]
    if not prompts:
        pytest.skip("no optional single-choice prompt here")
    person, prompt = people[0], prompts[0]
    before = person.me()["choices"]
    keep = [{"prompt_id": c["prompt_id"], "values": c["values"]} for c in before if c["prompt_id"] != prompt["id"]]
    try:
        r = person.patch("/profiles/me", json={"choices": [*keep, {"prompt_id": prompt["id"], "values": [prompt["options"][0].upper()]}]})
        assert r.status_code == 200
        mine = {c["prompt_id"]: c["values"] for c in r.json()["choices"]}
        assert mine[prompt["id"]] == [prompt["options"][0]]
    finally:
        person.patch("/profiles/me", json={"choices": [{"prompt_id": c["prompt_id"], "values": c["values"]} for c in before]})


def test_a_rule_on_a_prompt_that_does_not_allow_it_is_refused(people, info):
    forbidden = [p for p in info["profile"]["choices"] if not p["filter"]]
    if not forbidden:
        pytest.skip("every prompt allows filtering here")
    person = people[0]
    r = person.put("/preferences", json={"filters": [{"prompt_id": forbidden[0]["id"], "values": [forbidden[0]["options"][0]]}]})
    assert r.status_code == 422


def test_a_profile_is_only_ever_changed_a_part_at_a_time(people):
    person = people[-1]
    before = person.me()
    assert person.put("/profiles/me", json={**build_profile(person.api.info, 0), "name": before["name"]}).status_code == 405  # (no replacing)
    assert person.patch("/profiles/me", json={}).status_code == 200 and person.me() == before  # nothing named: nothing changes


# ---- photos -------------------------------------------------------------------------------------------------------


def test_photos_are_between_min_and_max_and_a_max_of_zero_is_a_server_without_photos(people, info):
    rule = info["profile"]["photos"]
    assert 0 <= rule["min"] <= rule["max"] <= 20
    if rule["max"] == 0:  # no photos at all: none can be added, and none is needed
        assert people[0].post("/photos", files={"file": ("p.jpg", b"x", "image/jpeg")}).status_code == 422


def test_photos_are_recognised_from_the_bytes_not_the_claim(people, info):
    if info["profile"]["photos"]["max"] == 0:
        pytest.skip("photos are off here")
    assert people[0].post("/photos", files={"file": ("p.jpg", b"definitely not an image", "image/jpeg")}).status_code == 415


def test_metadata_is_removed_from_a_stored_photo(people, info):
    rule = info["profile"]["photos"]
    if rule["max"] == 0:
        pytest.skip("photos are off here")
    person = next((p for p in people if len(p.me()["photos"]) < rule["max"]), None)
    if person is None:
        pytest.skip("every account already has the most photos")
    r = person.post("/photos", files={"file": ("p.jpg", jpeg(exif=True), "image/jpeg")})
    assert r.status_code == 201, r.text
    photo = r.json()
    try:
        served = person.get(f"/photos/{photo['id']}")
        assert served.status_code == 200 and served.headers["content-type"] == "image/jpeg"
        assert SECRET not in served.content and served.content[:2] == b"\xff\xd8"
    finally:
        person.delete(f"/photos/{photo['id']}")


def test_a_photo_can_be_deleted_only_by_its_owner(people, info):
    rule = info["profile"]["photos"]
    if rule["max"] == 0:
        pytest.skip("photos are off here")
    owner = next((p for p in people if len(p.me()["photos"]) < rule["max"]), None)
    if owner is None:
        pytest.skip("every account already has the most photos")
    photo = owner.post("/photos", files={"file": ("p.jpg", jpeg(), "image/jpeg")}).json()
    stranger = next(p for p in people if p is not owner)
    assert stranger.delete(f"/photos/{photo['id']}").status_code == 404
    assert owner.delete(f"/photos/{photo['id']}").status_code == 204
    assert owner.delete(f"/photos/{photo['id']}").status_code == 404


def test_a_photo_cannot_be_deleted_if_that_leaves_fewer_than_the_minimum(people, info):
    rule = info["profile"]["photos"]
    if rule["min"] == 0:
        pytest.skip("no photos are required here")
    person = people[-1]
    extra = [p["id"] for p in person.me()["photos"]][rule["min"]:]
    for photo_id in extra:  # (more than needed: put the person at exactly the minimum, and restore them afterwards)
        assert person.delete(f"/photos/{photo_id}").status_code == 204
    try:
        before = person.me()["photos"]
        assert len(before) == rule["min"]
        assert person.delete(f"/photos/{before[0]['id']}").status_code == 422
        assert person.me()["photos"] == before  # nothing was deleted
        assert person.get("/discovery").json()["paused"] is False  # and they were not paused
    finally:
        for _ in extra:
            person.post("/photos", files={"file": ("p.jpg", jpeg(), "image/jpeg")})


def test_photos_need_a_login(api, people, info):
    if info["profile"]["photos"]["max"] == 0 or not people[0].me()["photos"]:
        pytest.skip("no photo to fetch")
    assert api.http.get(f"/photos/{people[0].me()['photos'][0]['id']}").status_code == 401


def test_no_more_than_the_maximum_number_of_photos(people, info):
    rule = info["profile"]["photos"]
    if rule["max"] == 0:
        pytest.skip("photos are off here")
    person = people[-1]
    added = []
    try:
        while len(person.me()["photos"]) < rule["max"]:
            r = person.post("/photos", files={"file": ("p.jpg", jpeg(), "image/jpeg")})
            assert r.status_code == 201, r.text
            added.append(r.json()["id"])
        assert person.post("/photos", files={"file": ("p.jpg", jpeg(), "image/jpeg")}).status_code == 422
    finally:
        for photo_id in added:
            person.delete(f"/photos/{photo_id}")
