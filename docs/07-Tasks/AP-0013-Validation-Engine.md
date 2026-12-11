---
id: AP-0013
title: Validation engine with baseline
status: completed
priority: high
phase: M2
created: 2026-12-11
updated: 2026-12-11
dependencies: [AP-0007, AP-0008]
tags: [autopilot, task]
---

# AP-0013 — Validation engine with baseline

## Objective
Decide pass or fail from commands, never from the agent.

## Acceptance Criteria
- [x] Results are independent of agent output
- [x] Dependency-install step defined

## Files Changed
`engine/validation.py`, `engine/sandbox.py`, `contracts/config.py` (`validation.setup`), `test_validation.py`

## Testing
`./scripts/check.sh`: 232 passed, 2 skipped (live). Live tests: 2 passed.

## Completion Notes
Setup has unrestricted network and runs on the base commit only. New dependencies in a change are not installed. The network path of setup has not been exercised with a real package download.

## Related Notes
- [[Task-Execution]] · [[Dashboard]]
