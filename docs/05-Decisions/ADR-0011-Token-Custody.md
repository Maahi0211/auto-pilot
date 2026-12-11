---
id: ADR-0011
status: accepted
date: 2026-12-11
tags: [autopilot, architecture, adr, security]
---

# ADR-0011 — The API keeps the integration tokens

## Context
ADR-0010 chose user tokens but not where they live. The owner wants to connect Jira and GitHub from the web portal as well as the CLI.

## Options Considered
Tokens in the operating-system keychain on each machine; tokens in the API's database, encrypted; a GitHub App.

## Decision
The API stores the Jira and GitHub tokens in PostgreSQL, encrypted with Fernet. The key is in `~/.autopilot/secret.key` (mode 600) or `AUTOPILOT_SECRET_KEY`. A runner gets the GitHub token only while it holds a job lease, keeps it in memory and passes it to git through the environment. The Jira token never leaves the API. No API response returns either token.

## Rationale
One place to connect, for portal and CLI. The portal cannot reach a keychain.

## Consequences
Anyone who can read both the database and the key file can read the tokens. A registered runner can obtain the GitHub token while it has a job. This amends the keychain mention in ADR-0010.

## Risks
Same-user malware on this machine can read the key file. Mitigation: fine-grained token limited to chosen repositories; revoke on GitHub or `ap connect remove github`.

## Related Documents
- [[ADR-0010-Integrations]] · [[Security-Architecture]]
