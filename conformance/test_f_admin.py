"""The admin: its own token, suspension, and an audit log that never names the person.
Run last: suspending someone uses their sessions up, so each test logs them back in."""


def lookup(api, admin, **params):
    return api.http.get("/admin/accounts", headers=admin, params=params)


def audit(api, admin, limit=500):
    r = api.http.get("/admin/audit", headers=admin, params={"limit": limit})
    assert r.status_code == 200, r.text
    return r.json()


def test_the_admin_and_account_tokens_are_not_interchangeable(api, people, admin):
    assert api.http.get("/admin/audit", headers=people[0].headers).status_code == 401
    assert api.http.get("/me", headers=admin).status_code == 401
    assert api.http.get("/admin/audit").status_code == 401


def test_a_wrong_admin_password_is_refused(api, admin):
    assert api.http.post("/admin/sessions", json={"password": "this is not the admin password"}).status_code in (401, 429)


def test_the_admin_finds_an_account_by_email_or_profile_id(api, people, admin):
    person = people[0]
    by_email = lookup(api, admin, email=person.email)
    by_id = lookup(api, admin, profile_id=person.id)
    assert by_email.status_code == by_id.status_code == 200
    assert by_email.json() == by_id.json()
    found = by_email.json()
    assert found["id"] == person.id and found["email"] == person.email and found["status"] == "active"
    text = str(found).lower()
    assert "scrypt" not in text and "password" not in text and "birth" not in text


def test_finding_needs_exactly_one_key_and_an_unknown_account_is_a_404(api, admin):
    assert lookup(api, admin).status_code == 422
    assert lookup(api, admin, email="nobody-at-all@example.test").status_code == 404


def test_suspending_shows_the_note_at_login_ends_sessions_and_hides_the_person(api, people, admin):
    victim, watcher = people[-1], people[0]
    note = "Suspended by the conformance suite."
    r = api.http.post(f"/admin/accounts/{victim.id}/suspension", headers=admin, json={"note": note})
    try:
        assert r.status_code == 200 and r.json()["status"] == "suspended" and isinstance(r.json()["notified"], bool)
        login = api.http.post("/sessions", json={"email": victim.email, "password": victim.password})
        assert login.status_code == 403 and login.json() == {"detail": "account_suspended", "note": note}
        assert victim.get("/me").status_code == 401
        assert victim.id not in {c["id"] for c in watcher.get("/dating-pool").json()}
        assert watcher.post("/react", json={"profile_id": victim.id, "reaction": {"emoji": "❤️"}}).status_code == 404
        assert lookup(api, admin, email=victim.email).json()["suspension_note"] == note
    finally:
        lifted = api.http.delete(f"/admin/accounts/{victim.id}/suspension", headers=admin)
        assert lifted.status_code == 200 and lifted.json()["status"] == "active"
        victim.relogin()
    assert victim.get("/discovery").json()["paused"] is False  # everything is back


def test_a_suspension_needs_a_note_and_a_real_account(api, people, admin):
    assert api.http.post(f"/admin/accounts/{people[0].id}/suspension", headers=admin, json={"note": ""}).status_code == 422
    assert api.http.post("/admin/accounts/no-such-account/suspension", headers=admin, json={"note": "x"}).status_code == 404


def test_the_audit_log_has_times_actions_and_no_target(api, people, admin):
    entries = audit(api, admin)
    assert entries and all(set(e) == {"id", "at", "action", "ok"} for e in entries)
    actions = {e["action"] for e in entries}
    assert {"admin_login", "account_viewed", "account_suspended", "suspension_lifted"} <= actions
    text = str(entries)
    for person in people:
        assert person.id not in text and person.email not in text
    assert "conformance suite" not in text  # nor the note
    ids = [e["id"] for e in entries]
    assert ids == sorted(ids, reverse=True)  # newest first
