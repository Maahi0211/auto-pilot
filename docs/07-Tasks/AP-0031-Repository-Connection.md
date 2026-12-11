---
id: AP-0031
title: Repository connect and mapping
status: completed
priority: high
phase: M4
created: 2026-12-11
updated: 2026-12-11
tags: [autopilot, task]
---

# AP-0031 — Repository connect and mapping

## Acceptance Criteria
- [x] `ap repo` works

## Files Changed
`apps/api/src/autopilot_api/github.py`, `routes/user.py`, `cli/setup.py`, `contracts/config_file.py`

## Testing
`./scripts/check.sh`: 258 passed, 4 skipped (3 real-Claude, 1 browser), portal build and type check ok. Real-Claude tests: 3 passed. Browser test: 1 passed.

## Completion Notes
One repository per Jira project. **Never run against real GitHub.**

## Related Notes
- [[Code-Map]] · [[Dashboard]]
