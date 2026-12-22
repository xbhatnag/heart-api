"""Write spec/server-info.schema.json: the JSON Schema of what GET /config publishes.

That document is also the schema of a server's *published settings*: the part of a server's configuration that
belongs to the API (photo counts, questions, legal documents, rate limits...). A server's operational settings
(storage, SMTP, proxy) are its own business and are not here.

    python tools/extract_server_info_schema.py spec/openapi.yaml spec/server-info.schema.json

It is derived from spec/openapi.yaml (the source of truth), so run it after changing the `ServerConfig` schema there.
Needs PyYAML.
"""

import json
import sys

import yaml


def reachable(schemas: dict, root: str) -> set[str]:
    seen, todo = set(), [root]
    while todo:
        name = todo.pop()
        if name in seen:
            continue
        seen.add(name)
        todo += [ref.rsplit("/", 1)[1] for ref in refs(schemas[name])]
    return seen


def refs(node):
    if isinstance(node, dict):
        for key, value in node.items():
            if key == "$ref":
                yield value
            else:
                yield from refs(value)
    elif isinstance(node, list):
        for value in node:
            yield from refs(value)


def rewrite(node):
    if isinstance(node, dict):
        return {k: ("#/$defs/" + v.rsplit("/", 1)[1] if k == "$ref" else rewrite(v)) for k, v in node.items()}
    if isinstance(node, list):
        return [rewrite(v) for v in node]
    return node


def main(source: str, target: str) -> None:
    schemas = yaml.safe_load(open(source))["components"]["schemas"]
    names = reachable(schemas, "ServerConfig")
    root = rewrite(schemas["ServerConfig"])
    root["$schema"] = "https://json-schema.org/draft/2020-12/schema"
    root["$id"] = "https://heart.example/server-info.schema.json"
    root["$defs"] = {n: rewrite(schemas[n]) for n in sorted(names - {"ServerConfig"})}
    with open(target, "w", encoding="utf-8") as f:
        json.dump(root, f, indent=2)
        f.write("\n")


if __name__ == "__main__":
    main(*sys.argv[1:3])
