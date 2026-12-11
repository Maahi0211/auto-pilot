---
id: ADR-0010
status: accepted
date: 2026-12-11
tags: [autopilot, architecture, adr, integrations]
---

# ADR-0010 — Jira and GitHub over REST with user tokens

## Context
The brief suggests Jira OAuth or Atlassian MCP, and GitHub CLI first.

## Options Considered
OAuth 3LO; Atlassian MCP; API token. `gh`; REST with fine-grained token; GitHub App.

## Decision
Jira REST v3 with an API token, called only by the API. GitHub REST with a fine-grained token plus `git`. Poll before webhooks.

## Rationale
No app registration or public callback for local use; deterministic; the agent never receives Jira or GitHub access; token scope is explicit instead of inheriting a CLI login.

## Consequences
The user creates and rotates two tokens. GitHub token is needed on the runner and, read-only, by the API.

## Risks
Token leakage: keychain, encryption at rest, redaction. Atlassian token and scope rules should be re-checked at M4.

## Related Documents
- [[Jira-Integration]]
- [[GitHub-Integration]]
