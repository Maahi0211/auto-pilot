---
id: AP-0032
title: Trusted publisher and draft PR
status: completed
priority: high
phase: M4
created: 2026-12-11
updated: 2026-12-11
tags: [autopilot, task]
---

# AP-0032 — Trusted publisher and draft PR

## Acceptance Criteria
- [x] Retry creates no duplicate

## Files Changed
`engine/publisher.py`, `engine/workspace.py`

## Testing
`./scripts/check.sh`: 258 passed, 4 skipped (3 real-Claude, 1 browser), portal build and type check ok. Real-Claude tests: 3 passed. Browser test: 1 passed.

## Completion Notes
Verified with a local git remote and a stand-in API. **Authenticated HTTPS push to real GitHub is unverified.**

## Related Notes
- [[Code-Map]] · [[Dashboard]]
