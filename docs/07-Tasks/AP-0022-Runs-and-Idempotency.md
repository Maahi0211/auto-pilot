---
id: AP-0022
title: Runs, reservation, idempotency
status: completed
priority: high
phase: M3
created: 2026-12-11
updated: 2026-12-11
tags: [autopilot, task]
---

# AP-0022 — Runs, reservation, idempotency

## Acceptance Criteria
- [x] Duplicate active run returns conflict

## Files Changed
`apps/api/src/autopilot_api/services.py`, `models.py`, `routes/user.py`

## Testing
`./scripts/check.sh`: 258 passed, 4 skipped (3 real-Claude, 1 browser), portal build and type check ok. Real-Claude tests: 3 passed. Browser test: 1 passed.

## Completion Notes
A partial unique index backs the rule in the database.

## Related Notes
- [[Code-Map]] · [[Dashboard]]
