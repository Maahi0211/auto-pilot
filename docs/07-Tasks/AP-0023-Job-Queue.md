---
id: AP-0023
title: Job queue, leases, reaper
status: completed
priority: high
phase: M3
created: 2026-12-11
updated: 2026-12-11
tags: [autopilot, task]
---

# AP-0023 — Job queue, leases, reaper

## Acceptance Criteria
- [x] Concurrent claim and stale epoch tests

## Files Changed
`apps/api/src/autopilot_api/services.py`, `background.py`

## Testing
`./scripts/check.sh`: 258 passed, 4 skipped (3 real-Claude, 1 browser), portal build and type check ok. Real-Claude tests: 3 passed. Browser test: 1 passed.

## Completion Notes
Three deliveries, then the run fails.

## Related Notes
- [[Code-Map]] · [[Dashboard]]
