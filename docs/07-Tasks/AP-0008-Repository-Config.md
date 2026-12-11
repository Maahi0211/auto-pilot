---
id: AP-0008
title: autopilot.yaml schema and example
status: completed
priority: medium
phase: M1
created: 2026-12-11
updated: 2026-12-11
dependencies: [AP-0002]
tags: [autopilot, task]
---

# AP-0008 — autopilot.yaml schema and example

## Objective
A strict, tested schema for repository configuration.

## Acceptance Criteria
- [x] Invalid files are rejected with clear errors
- [x] `autopilot.example.yaml` parses

## Files Changed
`contracts/config.py`, `engine/config.py`, `autopilot.example.yaml`, `engine/tests/test_config.py`.

## Testing
`./scripts/check.sh` on 2026-12-11: format, lint and mypy clean; 132 tests passed.

## Completion Notes
The caller is responsible for reading the file from the base branch; that arrives with the workspace manager (AP-0012). The example sets `automation.enabled: false`, unlike the brief's sample.

## Related Notes
- [[Task-Execution]]
