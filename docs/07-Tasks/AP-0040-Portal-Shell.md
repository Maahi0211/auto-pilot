---
id: AP-0040
title: Portal shell, sign-in, client
status: completed
priority: high
phase: M5
created: 2026-12-11
updated: 2026-12-11
tags: [autopilot, task]
---

# AP-0040 — Portal shell, sign-in, client

## Acceptance Criteria
- [x] Authenticated navigation

## Files Changed
`apps/portal/{components,lib,app/layout.tsx}`, `scripts/start.sh`

## Testing
`./scripts/check.sh`: 258 passed, 4 skipped (3 real-Claude, 1 browser), portal build and type check ok. Real-Claude tests: 3 passed. Browser test: 1 passed.

## Completion Notes
The client is hand-written, not generated. No ESLint yet.

## Related Notes
- [[Code-Map]] · [[Dashboard]]
