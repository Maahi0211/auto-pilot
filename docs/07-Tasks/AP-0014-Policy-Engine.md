---
id: AP-0014
title: Policy engine on diffs
status: completed
priority: high
phase: M2
created: 2026-12-11
updated: 2026-12-11
dependencies: [AP-0008]
tags: [autopilot, task]
---

# AP-0014 — Policy engine on diffs

## Objective
Classify a finished change as allowed, needing approval, or forbidden.

## Acceptance Criteria
- [x] Protected, forbidden and secret cases tested

## Files Changed
`engine/policies.py`, `test_policy_events.py`

## Testing
`./scripts/check.sh`: 232 passed, 2 skipped (live). Live tests: 2 passed.

## Completion Notes
Secret detection is pattern based and does not look inside binary files. Weakened assertions are left to review.

## Related Notes
- [[Security-Architecture]] · [[Dashboard]]
