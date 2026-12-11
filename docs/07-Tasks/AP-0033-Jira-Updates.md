---
id: AP-0033
title: Jira outbox updates
status: completed
priority: high
phase: M4
created: 2026-12-11
updated: 2026-12-11
tags: [autopilot, task]
---

# AP-0033 — Jira outbox updates

## Acceptance Criteria
- [x] Exactly one comment after retries

## Files Changed
`apps/api/src/autopilot_api/services.py`, `jira.py`

## Testing
`./scripts/check.sh`: 258 passed, 4 skipped (3 real-Claude, 1 browser), portal build and type check ok. Real-Claude tests: 3 passed. Browser test: 1 passed.

## Completion Notes
Never moves an issue to a Done category.

## Related Notes
- [[Code-Map]] · [[Dashboard]]
