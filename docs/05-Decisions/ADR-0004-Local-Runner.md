---
id: ADR-0004
status: accepted
date: 2026-12-11
tags: [autopilot, architecture, adr]
---

# ADR-0004 — Outbound-only local runner with a single owner

## Context
Agent sign-in lives on a developer machine and must stay there.

## Options Considered
API executes agents; runner with inbound API; runner that polls.

## Decision
A host process that polls the API. Each runner has one owner and claims only that user's jobs. Runners never access the database.

## Rationale
No inbound ports, no credential movement, and use of a personal subscription stays individual.

## Consequences
A team needs one runner per person (or API providers). Nothing runs while the machine sleeps.

## Risks
Stale runners: leases with epochs.

## Related Documents
- [[Runner-Architecture]]
