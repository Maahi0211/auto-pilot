---
id: ADR-0005
status: accepted
date: 2026-12-11
tags: [autopilot, architecture, adr]
---

# ADR-0005 — One backend for portal and CLI

## Context
Both interfaces must share history, state and permissions.

## Options Considered
Standalone CLI with its own SQLite; shared API.

## Decision
Both are clients of the same REST and SSE API. Standalone mode is deferred.

## Rationale
One implementation of the rules; parity by construction.

## Consequences
The CLI needs the control plane running.

## Risks
Interfaces drift in coverage: parity table in [[CLI]] and [[Frontend-Portal]].

## Related Documents
- [[API-Design]]
