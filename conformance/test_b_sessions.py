"""Login, logout, session expiry, and changing a password."""

from datetime import datetime, timedelta, timezone

NEW_PASSWORD = "a new conformance password!"


def test_login_gives_a_token_and_an_expiry_inside_the_servers_lifetime(api, info, people):
    r = api.http.post("/sessions", json={"email": people[0].email, "password": people[0].password})
    assert r.status_code == 200 and set(r.json()) == {"token", "account_id", "expires_at"}
    expires = datetime.fromisoformat(r.json()["expires_at"].replace("Z", "+00:00"))
    lifetime = timedelta(days=info["sessions"]["lifetime_days"])
    assert timedelta(0) < expires - datetime.now(timezone.utc) <= lifetime + timedelta(minutes=5)


def test_a_wrong_password_and_an_unknown_email_get_the_same_answer(api, people):
    wrong = api.http.post("/sessions", json={"email": people[0].email, "password": "definitely not the password"})
    unknown = api.http.post("/sessions", json={"email": "nobody-at-all@example.test", "password": "definitely not the password"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


def test_the_email_is_not_case_sensitive(api, people):
    r = api.http.post("/sessions", json={"email": people[0].email.upper(), "password": people[0].password})
    assert r.status_code == 200


def test_requests_without_a_valid_token_are_refused(api, people):
    assert api.http.get("/profiles/me").status_code == 401
    assert api.http.get("/profiles/me", headers={"Authorization": "Bearer nonsense"}).status_code == 401


def test_logging_out_ends_that_session_only(api, people):
    person = people[0]
    other = api.http.post("/sessions", json={"email": person.email, "password": person.password}).json()["token"]
    assert api.http.delete("/sessions/current", headers={"Authorization": f"Bearer {other}"}).status_code == 204
    assert api.http.get("/profiles/me", headers={"Authorization": f"Bearer {other}"}).status_code == 401
    assert person.get("/profiles/me").status_code == 200


def test_logging_out_everywhere_ends_every_session(api, people):
    person = people[-1]
    other = api.http.post("/sessions", json={"email": person.email, "password": person.password}).json()["token"]
    assert person.delete("/sessions").status_code == 204
    assert person.get("/profiles/me").status_code == 401
    assert api.http.get("/profiles/me", headers={"Authorization": f"Bearer {other}"}).status_code == 401
    person.relogin()


def test_changing_the_password_needs_the_current_one_and_ends_other_sessions(api, people):
    person = people[1]
    elsewhere = api.http.post("/sessions", json={"email": person.email, "password": person.password}).json()["token"]
    refused = person.put("/accounts/password", json={"current_password": "not my password!", "new_password": NEW_PASSWORD})
    assert refused.status_code == 403
    assert person.put("/accounts/password", json={"current_password": person.password, "new_password": NEW_PASSWORD}).status_code == 204
    try:
        assert person.get("/profiles/me").status_code == 200  # this session stays
        assert api.http.get("/profiles/me", headers={"Authorization": f"Bearer {elsewhere}"}).status_code == 401
        assert api.http.post("/sessions", json={"email": person.email, "password": person.password}).status_code == 401
        assert api.http.post("/sessions", json={"email": person.email, "password": NEW_PASSWORD}).status_code == 200
    finally:  # put it back, so the account can be used again
        restored = person.put("/accounts/password", json={"current_password": NEW_PASSWORD, "new_password": person.password})
        assert restored.status_code == 204
        person.relogin()


def test_a_password_that_is_too_short_is_a_422_that_does_not_echo_it(api, people):
    r = people[0].put("/accounts/password", json={"current_password": people[0].password, "new_password": "xyzzy7"})
    assert r.status_code == 422 and "xyzzy7" not in json_text(r) and people[0].password not in json_text(r)


def json_text(response) -> str:
    return str(response.json().get("detail"))


def test_me_describes_the_account_and_never_a_password(people):
    me = people[0].me()
    assert me["name"]
    assert "email" not in me and people[0].email not in str(me)  # a session token can't be used to read the address
    assert not {"profile_created", "complete", "photos_missing", "selfie_pose_missing", "paused", "resume_at"} & set(me)  # discovery has its own route
    assert "password" not in str(me).lower() and "scrypt" not in str(me)
