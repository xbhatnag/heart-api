"""Write the JSON Schemas of what a server publishes about itself, into a directory (spec/):

    server-info.schema.json   what GET /server returns: who the server is (the `ServerInfo` schema)
    rules.schema.json         what GET /rules returns: what the server requires (the `Rules` schema)

Together they are the schema of a server's *published settings*: the part of a server's configuration that belongs to
the API (photo counts, questions, rules of conduct...). A server's operational settings (storage, SMTP, proxy) are its
own business and are not here.

    python tools/extract_server_info_schema.py spec/openapi.yaml spec

They are derived from spec/openapi.yaml (the source of truth), so run it after changing the `ServerInfo` or `Rules`
schema there. Needs PyYAML.
"""

import json
import sys
from pathlib import Path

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


DOCUMENTS = {"ServerInfo": "server-info.schema.json", "Rules": "rules.schema.json"}


def main(source: str, directory: str) -> None:
    schemas = yaml.safe_load(open(source))["components"]["schemas"]
    for schema, filename in DOCUMENTS.items():
        names = reachable(schemas, schema)
        root = rewrite(schemas[schema])
        root["$schema"] = "https://json-schema.org/draft/2020-12/schema"
        root["$id"] = f"https://heart.example/{filename}"
        root["$defs"] = {n: rewrite(schemas[n]) for n in sorted(names - {schema})}
        with open(Path(directory) / filename, "w", encoding="utf-8") as f:
            json.dump(root, f, indent=2)
            f.write("\n")


if __name__ == "__main__":
    main(*sys.argv[1:3])
