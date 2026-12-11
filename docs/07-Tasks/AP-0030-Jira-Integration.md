---
id: AP-0030
title: Jira connect, sync, `ap tasks`
status: completed
priority: high
phase: M4
created: 2026-12-11
updated: 2026-12-11
tags: [autopilot, task]
---

# AP-0030 — Jira connect, sync, `ap tasks`

## Acceptance Criteria
- [x] Filters and paging tested against a fake

## Files Changed
`apps/api/src/autopilot_api/jira.py`, `cli/setup.py`

## Testing
`./scripts/check.sh`: 258 passed, 4 skipped (3 real-Claude, 1 browser), portal build and type check ok. Real-Claude tests: 3 passed. Browser test: 1 passed.

## Completion Notes
**Never run against real Jira.** Only open issues of mapped projects; no sprint or assignee filters.

## Related Notes
- [[Code-Map]] · [[Dashboard]]
