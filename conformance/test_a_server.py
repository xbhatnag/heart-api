"""GET /config and the legal documents: what a server declares."""

import json

import jsonschema
import pytest

from conftest import SPEC


def test_server_info_is_public_and_matches_the_schema(api, server_schema):
    r = api.http.get("/config")  # no login
    assert r.status_code == 200
    jsonschema.Draft202012Validator(server_schema).validate(r.json())


def test_a_server_publishes_only_the_published_settings(info):
    assert set(info) == {"api_version", "server", "profile", "deck", "admirers", "accounts", "age", "legal",
                         "sessions", "rate_limits", "transparency"}
    text = json.dumps(info).lower()
    for operational in ("smtp", "data_dir", "storage", "forwarded", "scrypt"):
        assert operational not in text


def test_the_server_implements_this_version_of_the_spec(info):
    assert info["api_version"] == SPEC["info"]["version"]


def test_the_deck_size_is_set_by_the_server(info):
    assert 1 <= info["deck"]["size"] <= 50
    assert set(info["admirers"]) == {"size"} and 1 <= info["admirers"]["size"] <= 50  # its own, not the deck's


def test_a_server_defines_the_platforms_for_social_links_and_nothing_else_about_them(info):
    socials = info["profile"]["socials"]
    assert set(socials) == {"platforms"}  # every profile needs at least one link, and they show only to a match: no settings
    assert 1 <= len(socials["platforms"]) <= 30 and len(set(socials["platforms"])) == len(socials["platforms"])


def test_each_defined_legal_document_is_served_as_markdown_at_its_published_version(api, info):
    for name, published in info["legal"].items():
        r = api.http.get(f"/legal/{name}")  # no login
        if published is None:
            assert r.status_code == 404
            continue
        assert r.status_code == 200
        body = r.json()
        assert body["document"] == name and body["version"] == published["version"]
        assert body["updated_at"] == published["updated_at"] and isinstance(body["text"], str) and body["text"]


def test_an_unknown_document_is_a_404(api):
    assert api.http.get("/legal/cookies").status_code == 404


def test_the_minimum_age_is_null_or_between_13_and_99(info):
    assert info["age"]["minimum"] is None or 13 <= info["age"]["minimum"] <= 99


def test_rate_limits_are_published_per_action(info):
    assert set(info["rate_limits"]) == {"login", "signup", "upload", "react", "email_code", "password_reset"}
    for rule in filter(None, info["rate_limits"].values()):
        assert set(rule) == {"limit", "window_seconds", "cooldown_minutes"} and rule["limit"] >= 1


def test_the_abuse_contact_is_an_email_address_or_null(info):
    contact = info["server"]["abuse_contact"]
    assert contact is None or ("@" in contact and " " not in contact)


@pytest.mark.parametrize("path", ["/deck", "/matches", "/me", "/me/profile"])
def test_routes_that_need_a_login_say_so(api, path):
    assert api.http.get(path).status_code in (401, 405)
