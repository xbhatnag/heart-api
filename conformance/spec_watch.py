"""Checks every response the suite receives against spec/openapi.yaml.

The suite's own tests say what a server must *do*. This says that what it answers is what the spec *declares*: the route
exists, the status code is one the spec lists for it, and a JSON body is valid against the schema the spec gives for that
status (no missing or extra fields, the right types, only the allowed enum values). So the spec is tested as well as the
server, and a field the spec forgot, or one the server forgot, shows up here.

Errors are only partly declared: the spec lists the error statuses a route is known for, but not every route spells out that
any of them may answer 401 (not logged in), 403, 404 or 429 (rate limited). Those four are accepted anywhere, and checked
only to be a JSON object with a `detail`. Anything else the spec doesn't list for a route is reported.
"""

import re
from pathlib import Path

import jsonschema
import yaml

SPEC_PATH = Path(__file__).resolve().parents[1] / "spec" / "openapi.yaml"
SPEC = yaml.safe_load(SPEC_PATH.read_text())

ANYWHERE = {401, 403, 404, 429}


class SpecWatch:
    def __init__(self, spec: dict = SPEC):
        self.spec = spec
        self.seen = 0
        self.problems: set[str] = set()
        routes = [(path, ops) for path, ops in spec["paths"].items()]
        routes.sort(key=lambda route: route[0].count("{"))  # a literal path wins over a template that could also match it
        self.routes = [(re.compile("^" + re.sub(r"\{[^}]+\}", "[^/]+", path) + "$"), path, ops) for path, ops in routes]

    def hook(self, response) -> None:
        """An httpx response hook. It never raises: what is wrong is collected, and one test reports it at the end."""
        try:
            response.read()
            self.check(response)
        except Exception as error:  # a checking bug must not look like a server failure in whichever test was running
            self.problems.add(f"the checker itself failed on {response.request.method} {response.request.url.path}: {error!r}")

    def check_rate_limit_headers(self, response, where: str) -> None:
        """Rate limits are only ever seen in these headers (the spec's `info.description`): all three together, well formed,
        and on every 429, which can only come from a limit."""
        names = ("x-ratelimit-limit", "x-ratelimit-remaining", "x-ratelimit-reset")
        present = [name for name in names if name in response.headers]
        if response.status_code == 429 and len(present) != 3:
            self.problems.add(f"{where}: a 429 must carry X-RateLimit-Limit, -Remaining and -Reset (it has {present or 'none'})")
        if not present or len(present) == 3 and self.rate_limit_headers_are_valid(response.headers):
            return
        if len(present) != 3:
            self.problems.add(f"{where}: X-RateLimit-* headers come all three together (only {present})")
        else:
            self.problems.add(f"{where}: malformed X-RateLimit-* headers: {[response.headers[n] for n in names]}")

    @staticmethod
    def rate_limit_headers_are_valid(headers) -> bool:
        limit, remaining, reset = (headers["x-ratelimit-limit"], headers["x-ratelimit-remaining"], headers["x-ratelimit-reset"])
        if not (limit.isdigit() and remaining.isdigit()) or not 1 <= int(limit) or int(remaining) > int(limit):
            return False
        return re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?Z", reset) is not None

    def check(self, response) -> None:
        self.seen += 1
        method, path, status = response.request.method.lower(), response.request.url.path, response.status_code
        where = f"{method.upper()} {path} -> {status}"
        self.check_rate_limit_headers(response, where)
        for pattern, template, operations in self.routes:
            if pattern.match(path):
                break
        else:
            # (A route the spec doesn't have must answer 404: the suite checks that removed routes are gone.)
            if status != 404:
                self.problems.add(f"{where}: no such route in the spec")
            return
        operation = operations.get(method)
        if operation is None:
            if status != 405:  # (and a method the spec doesn't have for a route must answer 405)
                self.problems.add(f"{where}: the spec has no {method.upper()} for {template}")
            return
        declared = operation["responses"].get(str(status))
        is_json = response.headers.get("content-type", "").startswith("application/json")
        if declared is None:
            if status in ANYWHERE and is_json and isinstance(response.json(), dict) and "detail" in response.json():
                return
            self.problems.add(f"{where}: the spec doesn't list {status} for {method.upper()} {template}")
            return
        schema = ((declared.get("content") or {}).get("application/json") or {}).get("schema")
        if schema is None or not is_json or not response.content:
            return
        # The spec's own components travel with the schema, so that its `$ref`s ("#/components/schemas/Me") resolve.
        validator = jsonschema.Draft202012Validator({**schema, "components": self.spec["components"]})
        for error in sorted(validator.iter_errors(response.json()), key=lambda e: list(e.absolute_path))[:3]:
            location = ".".join(str(p) for p in error.absolute_path) or "(body)"
            self.problems.add(f"{where}: {location}: {error.message[:160]}")
