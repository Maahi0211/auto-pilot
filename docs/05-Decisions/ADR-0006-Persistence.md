---
id: ADR-0006
status: accepted
date: 2026-12-11
tags: [autopilot, architecture, adr]
---

# ADR-0006 — PostgreSQL for shared state, SQLite on the runner for checkpoints

## Context
The brief proposes the LangGraph PostgreSQL checkpointer and also forbids giving an untrusted runner broad database access. The PostgreSQL checkpointer needs a direct database connection.

## Options Considered
1. PostgreSQL checkpointer with a restricted database role.
2. A custom checkpointer over the API.
3. SQLite checkpointer on the runner.

## Decision
Option 3. PostgreSQL holds all shared state; the runner reports state to the API.

## Rationale
No database access from runners. Checkpoints sit next to the workspace they depend on, so moving them would not move a run anyway. Option 2 is more code with no MVP benefit.

## Consequences
Resume is pinned to one runner. Losing its disk loses in-flight runs, which are then failed and can be retried.

## Risks
Multi-runner failover later needs option 2 plus workspace transfer.

## Related Documents
- [[Database-Design]]
