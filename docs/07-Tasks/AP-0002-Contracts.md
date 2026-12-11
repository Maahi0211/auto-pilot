---
id: AP-0002
title: Shared schemas and state machines
status: completed
priority: high
phase: M1
created: 2026-12-11
updated: 2026-12-11
dependencies: [AP-0001]
tags: [autopilot, task]
---

# AP-0002 — Shared schemas and state machines

## Objective
Pydantic models used by API, runner, engine and CLI.

## Acceptance Criteria
- [x] Task and run statuses with allowed transitions matching ARCHITECTURE.md section 14
- [x] AgentRequest, AgentResult, error categories, event envelope, review finding
- [x] Every illegal run transition rejected by a test
- [x] No dependency on FastAPI, SQLAlchemy or LangGraph

## Files Changed
See [[Code-Map]].

## Testing
`./scripts/check.sh` on 2026-12-11: format, lint and mypy clean; 132 tests passed.

## Completion Notes
Added a `ready` to `blocked` task transition that the diagram lacked, and updated ARCHITECTURE.md.

## Related Notes
- [[Database-Design]] · [[Dashboard]]
