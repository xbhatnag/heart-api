"""GET /server, GET /rules and the legal documents: what a server declares."""

import json
from datetime import date, timedelta

import jsonschema
import pytest

from conftest import SPEC


def test_server_info_and_rules_are_public_and_match_their_schemas(api, server_schema, rules_schema):
    for path, schema in (("/server", server_schema), ("/rules", rules_schema)):
        r = api.http.get(path)  # no login
        assert r.status_code == 200, path
        jsonschema.Draft202012Validator(schema).validate(r.json())


def test_a_server_publishes_only_the_published_settings(api):
    assert set(api.server) == {"api_version", "name", "description", "abuse_contact", "transparency"}
    assert set(api.rules) == {"conduct", "profile", "dating_pool", "likes_you", "accounts", "age", "sessions"}
    text = (json.dumps(api.server) + json.dumps(api.rules)).lower()
    for operational in ("smtp", "data_dir", "storage", "forwarded", "scrypt"):
        assert operational not in text


def test_the_server_implements_this_version_of_the_spec(info):
    assert info["api_version"] == SPEC["info"]["version"]


def test_the_dating_pool_size_is_set_by_the_server(info):
    assert 1 <= info["dating_pool"]["size"] <= 50
    assert set(info["likes_you"]) == {"size"} and 1 <= info["likes_you"]["size"] <= 50  # its own, not the dating pool's


def test_the_email_delay_is_a_number_of_days_the_server_sets(info):
    email = info["accounts"]["email"]
    assert set(email) == {"allowed_domains", "reuse_delay_days"}
    assert isinstance(email["reuse_delay_days"], int) and 0 <= email["reuse_delay_days"] <= 365  # 0: an address is free at once


def test_a_server_defines_the_platforms_for_social_links_and_nothing_else_about_them(info):
    socials = info["profile"]["socials"]
    assert set(socials) == {"platforms"}  # every profile needs at least one link, and the person who likes back is given them once: no settings
    assert 1 <= len(socials["platforms"]) <= 30 and len(set(socials["platforms"])) == len(socials["platforms"])


def in_effect(api, name):
    """The terms or policy in effect now, or None where the server has none."""
    r = api.http.get(f"/legal/{name}")  # no login
    if r.status_code == 404:
        return None
    assert r.status_code == 200
    return r.json()


@pytest.mark.parametrize("name", ["terms", "policy"])
def test_the_document_in_effect_is_markdown_with_an_effective_date(api, name):
    doc = in_effect(api, name)
    if doc is None:
        pytest.skip(f"this server has no {name} in effect")
    assert doc["document"] == name and doc["effective"] is True
    assert isinstance(doc["content"], str) and doc["content"]
    assert date.fromisoformat(doc["effective_date"]) <= date.today() + timedelta(days=1)  # (a clock a day off is not a failure)
    assert set(doc) == {"document", "effective_date", "effective", "content", "succeeded_by"}


@pytest.mark.parametrize("name", ["terms", "policy"])
def test_a_document_is_found_by_its_effective_date_and_names_its_successor(api, name):
    doc = in_effect(api, name)
    if doc is None:
        pytest.skip(f"this server has no {name} in effect")
    same = api.http.get(f"/legal/{name}/{doc['effective_date']}")
    assert same.status_code == 200 and same.json() == doc
    if doc["succeeded_by"] is not None:
        assert doc["succeeded_by"] > doc["effective_date"]
        newer = api.http.get(f"/legal/{name}/{doc['succeeded_by']}")  # announced ahead, or already in effect
        assert newer.status_code == 200
        assert newer.json()["effective_date"] == doc["succeeded_by"] and newer.json()["document"] == name


def test_a_date_with_no_document_is_a_404_and_a_bad_date_is_a_422(api):
    assert api.http.get("/legal/terms/1900-01-01").status_code == 404
    assert api.http.get("/legal/terms/not-a-date").status_code == 422


def test_only_terms_and_policy_are_legal_documents(api):
    for name in ("cookies", "rules", "privacy"):
        assert api.http.get(f"/legal/{name}").status_code in (404, 422), name


def test_the_rules_of_conduct_are_text(info):
    assert isinstance(info["conduct"], str) and len(info["conduct"]) <= 10000  # empty: none


def test_the_minimum_age_is_null_or_between_18_and_99(info):
    assert info["age"]["minimum"] is None or 18 <= info["age"]["minimum"] <= 99


def test_rate_limits_are_not_published(info):
    assert "rate_limits" not in info  # they are only seen in the X-RateLimit-* headers of limited requests


def test_the_abuse_contact_is_an_email_address_or_null(info):
    contact = info["abuse_contact"]
    assert contact is None or ("@" in contact and " " not in contact)


@pytest.mark.parametrize("path", ["/dating-pool", "/matches", "/profiles/me", "/socials", "/preferences"])
def test_routes_that_need_a_login_say_so(api, path):
    assert api.http.get(path).status_code in (401, 405)
