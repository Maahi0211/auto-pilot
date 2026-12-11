---
id: AP-0042
title: Run detail: logs, plan, results, approval
status: completed
priority: high
phase: M5
created: 2026-12-11
updated: 2026-12-11
tags: [autopilot, task]
---

# AP-0042 — Run detail: logs, plan, results, approval

## Acceptance Criteria
- [x] Matches CLI state

## Files Changed
`apps/portal/app/runs/`

## Testing
`./scripts/check.sh`: 258 passed, 4 skipped (3 real-Claude, 1 browser), portal build and type check ok. Real-Claude tests: 3 passed. Browser test: 1 passed.

## Completion Notes
Revise, reject, cancel and retry buttons are not covered by the browser test; their API calls are tested.

## Related Notes
- [[Code-Map]] · [[Dashboard]]
