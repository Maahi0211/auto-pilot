---
id: AP-0016
title: Event model and redaction
status: completed
priority: high
phase: M2
created: 2026-12-11
updated: 2026-12-11
dependencies: [AP-0002]
tags: [autopilot, task]
---

# AP-0016 — Event model and redaction

## Objective
A numbered record of each run without secrets.

## Acceptance Criteria
- [x] Secrets removed in tests

## Files Changed
`engine/events.py`, `engine/redaction.py`

## Testing
`./scripts/check.sh`: 232 passed, 2 skipped (live). Live tests: 2 passed.

## Completion Notes
Unknown secret formats pass through.

## Related Notes
- [[Security-Architecture]] · [[Dashboard]]
