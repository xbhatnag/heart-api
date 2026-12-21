# Heart API

The specification of **Heart**, an open-source intimacy API: accounts, profiles, a deck, reactions and matches, for
communities that run their own servers.

This repo holds only the API. The server and clients live in their own repos and are built against it:
[`heart-server`](../heart-server) is what a community installs and runs, [`heart-web`](../heart-web) is the web client
it serves, and [`heart-cli`](../heart-cli) is a command-line client. They are meant to be used, not only read. Anyone building their own server or client can work
straight from this API, or consult those two.

| | |
|---|---|
| `spec/openapi.json` | The OpenAPI 3.1 document. **It is the source of truth**: a server's generated document must equal it. |
| `spec/server-info.schema.json` | JSON Schema of what `GET /server` publishes, which is also the schema of a server's *published settings* (operational settings such as storage and SMTP are the server's own). |
| `docs/` | The API explained by topic (below). |
| `conformance/` | A black-box test suite that checks any server against the spec, over HTTP. |
| `tools/` | Small scripts that derive files from the spec. |

## Read it by topic

1. [Overview](docs/overview.md): the shape of the API, and what a server declares in `GET /server`.
2. [Accounts and sessions](docs/accounts.md): signup, email confirmation, login, expiry, passwords, deletion.
3. [Profiles](docs/profiles.md): the stages, photos, the selfie-pose video, questions, multiple-choice prompts, who sees whom.
4. [Discovery](docs/discovery.md): the deck, reactions, admirers, matches, and hiding.
5. [Legal documents and minimum age](docs/legal-and-age.md).
6. [Rate limits](docs/rate-limits.md).
7. [Admin](docs/admin.md): suspension and the audit log.
8. [Transparency statistics](docs/transparency.md).
9. [Conformance suite](docs/conformance.md): how to test a server.

## Versioning

The spec is versioned with semantic version tags (the current version is in `spec/openapi.json` at
`info.version`). A server states which version it implements in `GET /server` (`api_version`), and a client
should check it. A change is made here first, then in the conformance suite, then in servers and clients.

## Design rules the spec keeps

- **Structured data, never prose.** `GET /server` and every response carry facts; each client words them.
  (Error `detail` strings are still English.)
- **Servers declare, clients adapt.** Everything a server may vary is a published setting.
- **No pay-to-play.** Nothing in the API can be bought to change what you see or its order.
- **Privacy by construction.** A response model has no field for what it must not show; tests walk the schema to keep it that way.
