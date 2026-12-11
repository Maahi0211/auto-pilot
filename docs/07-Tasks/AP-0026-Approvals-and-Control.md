---
id: AP-0026
title: Approvals, cancel, retry, kill switch
status: completed
priority: high
phase: M3
created: 2026-12-11
updated: 2026-12-11
tags: [autopilot, task]
---

# AP-0026 — Approvals, cancel, retry, kill switch

## Acceptance Criteria
- [x] Capacity freed while waiting

## Files Changed
`apps/api/src/autopilot_api/services.py`, `cli/runs.py`, `cli/main.py`

## Testing
`./scripts/check.sh`: 258 passed, 4 skipped (3 real-Claude, 1 browser), portal build and type check ok. Real-Claude tests: 3 passed. Browser test: 1 passed.

## Completion Notes
Approvals do not expire.

## Related Notes
- [[Code-Map]] · [[Dashboard]]
