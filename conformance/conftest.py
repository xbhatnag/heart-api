"""Black-box fixtures: a base URL, a pool of already-registered accounts, and what the server says it requires.

The suite never creates accounts or reads email. It is given accounts that are already registered and confirmed
(HEART_ACCOUNTS), logs each in once, and builds each profile from what GET /rules says the server requires.
"""

import itertools
import json
import os
import struct
from pathlib import Path

import httpx
import pytest

from spec_watch import SPEC, SpecWatch

SECRET = b"GPS 51.5072N 0.1276W Canon EOS"
SCHEMAS = Path(__file__).resolve().parents[1] / "spec"


def setting(name: str, required: bool = True) -> str | None:
    value = os.environ.get(name)
    if not value and required:
        pytest.exit(
            f"{name} is not set. The suite needs HEART_BASE_URL, HEART_ACCOUNTS (a JSON file of confirmed accounts: "
            "[{\"email\", \"password\"}, ...]) and, for the moderator tests, HEART_MODERATOR_PASSWORD.",
            returncode=2,
        )
    return value


def jpeg(exif: bool = True) -> bytes:
    """A structurally valid JPEG, optionally with EXIF and a comment that hold a secret."""
    jfif = b"JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00"
    out = b"\xff\xd8" + b"\xff\xe0" + struct.pack(">H", len(jfif) + 2) + jfif
    if exif:
        out += b"\xff\xe1" + struct.pack(">H", len(SECRET) + 8) + b"Exif\x00\x00" + SECRET
        out += b"\xff\xfe" + struct.pack(">H", len(SECRET) + 2) + SECRET
    out += b"\xff\xda" + struct.pack(">H", 8) + b"\x01\x01\x00\x00\x3f\x00"
    return out + b"\x12\x34\x56" + b"\xff\xd9"


def mp4(seconds: float = 5, secret: bool = True) -> bytes:
    """A structurally valid MP4 of the given length. With `secret` it carries what a phone would put in a video: a
    udta box with a GPS position and device name, a uuid box, and creation times."""

    def box(kind: bytes, payload: bytes = b"") -> bytes:
        return struct.pack(">I4s", len(payload) + 8, kind) + payload

    created, timescale = 3_700_000_000, 1000
    flags = b"\x00\x00\x00\x00"  # version 0
    duration = int(seconds * timescale)
    mvhd = box(b"mvhd", flags + struct.pack(">IIII", created, created, timescale, duration) + b"\x00" * 80)
    tkhd = box(b"tkhd", flags + struct.pack(">II", created, created) + b"\x00" * 72)
    mdhd = box(b"mdhd", flags + struct.pack(">IIII", created, created, timescale, duration) + b"\x00" * 4)
    trak = box(b"trak", tkhd + box(b"mdia", mdhd))
    udta = box(b"udta", box(b"\xa9xyz", SECRET)) if secret else b""
    extra = box(b"uuid", b"\x00" * 16 + SECRET) if secret else b""
    return box(b"ftyp", b"isom\x00\x00\x00\x00isom") + box(b"moov", mvhd + trak + udta) + extra + box(b"mdat", b"\x01\x02\x03\x04" * 8)


class Person:
    """One pre-registered account, logged in."""

    def __init__(self, api: "Api", email: str, password: str):
        self.api, self.email, self.password = api, email, password
        self.relogin()

    def relogin(self) -> None:
        """Log in again, replacing this person's token (for tests that end their sessions)."""
        r = self.api.http.post("/sessions", json={"email": self.email, "password": self.password})
        assert r.status_code == 200, f"can't log in {self.email}: {r.status_code} {r.text}"
        self.token = r.json()["token"]
        self.id = r.json()["account_id"]
        self.headers = {"Authorization": f"Bearer {self.token}"}

    def get(self, path, **kw):
        return self.api.http.get(path, headers=self.headers, **kw)

    def post(self, path, **kw):
        return self.api.http.post(path, headers=self.headers, **kw)

    def put(self, path, **kw):
        return self.api.http.put(path, headers=self.headers, **kw)

    def patch(self, path, **kw):
        return self.api.http.patch(path, headers=self.headers, **kw)

    def delete(self, path, **kw):
        return self.api.http.delete(path, headers=self.headers, **kw)

    def me(self) -> dict:
        r = self.get("/profiles/me")
        assert r.status_code == 200, r.text
        return r.json()


class Api:
    def __init__(self, base_url: str):
        self.watch = SpecWatch()  # every response is checked against spec/openapi.yaml; test_zz_the_spec reports what's wrong
        self.http = httpx.Client(base_url=base_url, timeout=30, event_hooks={"response": [self.watch.hook]})
        self.server = self.http.get("/server").json()  # who the server is
        self.rules = self.http.get("/rules").json()  # what it requires
        self.info = {**self.server, **self.rules}  # both, for the tests (and the builders below) that need to read across them
        self.selfie_observed: dict = {}  # what the server said while the first account made its selfie-pose video


def make_selfie(person: "Person", rule: dict, observed: dict | None = None) -> None:
    """Give an account its selfie-pose video through the API. A server that uses them requires them of everyone, so every
    account has to make one before it can be in discovery, and there is never an account without one to test on afterwards. So the
    first account's steps are checked as they happen: `observed` is filled with what the server said at each (as plain data),
    and test_c_selfie_pose.py makes its assertions from that."""
    seen = observed if observed is not None else {}

    def answer(r):
        return {"status": r.status_code, "json": r.json() if r.headers.get("content-type", "").startswith("application/json") else None}

    video = {"file": ("selfie.mp4", mp4(rule["seconds"], secret=True), "video/mp4")}
    seen["upload_before_a_pose"] = answer(person.post("/selfie-pose", files=video))
    seen["given"] = answer(person.post("/selfie-pose/challenge"))
    seen["given_again"] = answer(person.post("/selfie-pose/challenge"))
    seen["not_a_video"] = answer(person.post("/selfie-pose", files={"file": ("s.mp4", b"definitely not a video", "video/mp4")}))
    seen["wrong_length"] = answer(person.post("/selfie-pose", files={"file": ("s.mp4", mp4(rule["seconds"] + 30), "video/mp4")}))
    seen["given_after_refusals"] = answer(person.post("/selfie-pose/challenge"))
    seen["me_before"] = person.me()["selfie_pose"]
    seen["kept"] = answer(person.post("/selfie-pose", files=video))
    assert seen["kept"]["status"] == 201, seen["kept"]
    served = person.get(f"/selfie-pose/{person.id}")
    seen["served"] = {"status": served.status_code, "type": served.headers.get("content-type"), "bytes": served.content}
    seen["me_after"] = person.me()


def build_socials(info: dict, n: int) -> list[dict]:
    """Social links for this server: one is all a person needs (`PUT /socials`, which is not part of a profile)."""
    return [{"platform": info["profile"]["socials"]["platforms"][0], "handle": f"@tester{n}"}]


def build_profile(info: dict, n: int) -> dict:
    """A valid profile for this server, worked out from what it publishes."""
    profile = info["profile"]
    body: dict = {"name": f"Tester{n}"}
    description = profile["description"]
    if description["min_length"]:  # above 0, a description is required
        text = "Hello from the conformance suite, number %d. " % n
        text = (text * (description["min_length"] // len(text) + 1))[: max(description["min_length"], 1)]
        body["description"] = text[: description["max_length"]]
    prompts = profile["prompts"]
    questions = prompts["questions"]
    required = [q for q in questions if q["min_length"] > 0]  # a minimum above 0 is how a question is required
    needed = max(prompts["min_answers"], len(required))
    chosen = list({q["id"]: q for q in [*required, *questions]}.values())[:needed]  # the required ones first

    def answer_to(q: dict) -> str:
        text = ("An answer. " * (q["min_length"] // 11 + 1))[: max(q["min_length"], 5)]
        return text[: q["max_length"]]

    body["answers"] = [{"question_id": q["id"], "text": answer_to(q)} for q in chosen]
    body["choices"] = [
        {"prompt_id": c["id"], "values": c["options"][: c["min"]]} for c in profile["choices"] if c["min"] > 0  # (a min above 0: required)
    ]
    return body


@pytest.fixture(scope="session")
def api() -> Api:
    return Api(setting("HEART_BASE_URL"))


@pytest.fixture(scope="session")
def info(api) -> dict:
    return api.info


@pytest.fixture(scope="session")
def people(api) -> list[Person]:
    path = setting("HEART_ACCOUNTS")
    accounts = json.loads(Path(path).read_text())
    if len(accounts) < 3:
        pytest.exit("HEART_ACCOUNTS needs at least 3 accounts (6 or more is better).", returncode=2)
    out = []
    for n, account in enumerate(accounts):
        person = Person(api, account["email"], account["password"])
        if person.me()["name"] is None:  # (nothing yet: a profile begins with the first PATCH)
            r = person.patch("/profiles/me", json=build_profile(api.info, n))
            assert r.status_code == 200, f"can't build a profile for {person.email}: {r.text}"
        if not person.get("/socials").json():
            r = person.put("/socials", json=build_socials(api.info, n))
            assert r.status_code == 200, f"can't set social links for {person.email}: {r.text}"
        photos = api.info["profile"]["photos"]
        for _ in range(max(0, photos["min"] - len(person.me()["photos"]))):  # (a server without photos has a min of 0)
            r = person.post("/photos", files={"file": ("p.jpg", jpeg(), "image/jpeg")})
            assert r.status_code == 201, r.text
        selfie = api.info["profile"]["selfie_pose"]
        if selfie["enabled"] and not person.me()["selfie_pose"]:  # where a server uses it, it is required of everyone
            make_selfie(person, selfie, api.selfie_observed if not api.selfie_observed else None)
        r = person.post("/discovery/resume")  # (every account starts paused: it is the person's to start)
        assert r.status_code == 200 and r.json()["paused"] is False, f"{person.email} can't be put in discovery after setup: {r.status_code} {r.text}"
        out.append(person)
    return out


class Pairs:
    """Likes and rejects are permanent, so each test that needs two people with nothing between them takes a pair no
    other test has used. N accounts give N(N-1)/2."""

    def __init__(self, people: list[Person]):
        self.unused = list(itertools.combinations(people, 2))

    def fresh(self) -> tuple[Person, Person]:
        if not self.unused:
            pytest.skip("no unused pair of accounts left: give the suite more accounts, or a fresh server")
        return self.unused.pop(0)

    def partners(self, x: Person) -> list[Person]:
        """Everyone x has an unused pair with, for a test that needs one person to deal with several others."""
        return [q if p.id == x.id else p for p, q in self.unused if x.id in (p.id, q.id)]

    def use(self, x: Person, y: Person) -> None:
        """Mark a pair used when a test decides on someone it didn't take from `fresh` (a person in a dating pool)."""
        self.unused = [p for p in self.unused if {p[0].id, p[1].id} != {x.id, y.id}]


@pytest.fixture(scope="session")
def pairs(people) -> Pairs:
    return Pairs(people)


@pytest.fixture(scope="session")
def moderator(api) -> dict:
    password = setting("HEART_MODERATOR_PASSWORD", required=False)
    if not password:
        pytest.skip("HEART_MODERATOR_PASSWORD is not set")
    r = api.http.post("/moderation/sessions", json={"password": password})
    assert r.status_code == 200, f"moderator login failed: {r.status_code} {r.text}"
    return {"Authorization": f"Bearer {r.json()['token']}"}


@pytest.fixture(scope="session")
def server_schema() -> dict:
    return json.loads((SCHEMAS / "server-info.schema.json").read_text())


@pytest.fixture(scope="session")
def rules_schema() -> dict:
    return json.loads((SCHEMAS / "rules.schema.json").read_text())
