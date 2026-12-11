---
id: AP-0043
title: Repositories and settings pages
status: completed
priority: high
phase: M5
created: 2026-12-11
updated: 2026-12-11
tags: [autopilot, task]
---

# AP-0043 — Repositories and settings pages

## Acceptance Criteria
- [x] Connect and configure

## Files Changed
`apps/portal/app/{repositories,settings}/`

## Testing
`./scripts/check.sh`: 258 passed, 4 skipped (3 real-Claude, 1 browser), portal build and type check ok. Real-Claude tests: 3 passed. Browser test: 1 passed.

## Completion Notes
To change a repository, add it again with new values; there is no edit button.

## Related Notes
- [[Code-Map]] · [[Dashboard]]
