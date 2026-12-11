---
id: AP-0025
title: Events, streaming, `ap runs`
status: completed
priority: high
phase: M3
created: 2026-12-11
updated: 2026-12-11
tags: [autopilot, task]
---

# AP-0025 — Events, streaming, `ap runs`

## Acceptance Criteria
- [x] Live logs resume after reconnect

## Files Changed
`apps/api/src/autopilot_api/routes/user.py`, `views.py`, `cli/runs.py`

## Testing
`./scripts/check.sh`: 258 passed, 4 skipped (3 real-Claude, 1 browser), portal build and type check ok. Real-Claude tests: 3 passed. Browser test: 1 passed.

## Completion Notes
Nothing further.

## Related Notes
- [[Code-Map]] · [[Dashboard]]
