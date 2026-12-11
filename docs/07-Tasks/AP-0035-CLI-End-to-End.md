---
id: AP-0035
title: CLI end to end, JSON, exit codes
status: in-review
priority: high
phase: M4
created: 2026-12-11
updated: 2026-12-11
tags: [autopilot, task]
---

# AP-0035 — CLI end to end, JSON, exit codes

## Acceptance Criteria
- [ ] CLI criteria in [[Scope]] pass

## Files Changed
`packages/cli/`

## Testing
`./scripts/check.sh`: 258 passed, 4 skipped (3 real-Claude, 1 browser), portal build and type check ok. Real-Claude tests: 3 passed. Browser test: 1 passed.

## Completion Notes
Passes against stand-ins. Open: one run against real Jira and GitHub. `ap` prompts were tested through the test runner, not typed by a person.

## Related Notes
- [[Code-Map]] · [[Dashboard]]
