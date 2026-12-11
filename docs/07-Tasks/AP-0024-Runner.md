---
id: AP-0024
title: Runner registration, heartbeat, executor
status: completed
priority: high
phase: M3
created: 2026-12-11
updated: 2026-12-11
tags: [autopilot, task]
---

# AP-0024 — Runner registration, heartbeat, executor

## Acceptance Criteria
- [x] Queued run executes end to end

## Files Changed
`packages/runner/`, `cli/runner.py`, `contracts/protocol.py`, `routes/runner.py`

## Testing
`./scripts/check.sh`: 258 passed, 4 skipped (3 real-Claude, 1 browser), portal build and type check ok. Real-Claude tests: 3 passed. Browser test: 1 passed.

## Completion Notes
Also rehearsed with a real background process and real Claude Code.

## Related Notes
- [[Code-Map]] · [[Dashboard]]
