---
id: AP-0021
title: Sign-in, tokens, `ap login`
status: completed
priority: high
phase: M3
created: 2026-12-11
updated: 2026-12-11
tags: [autopilot, task]
---

# AP-0021 — Sign-in, tokens, `ap login`

## Acceptance Criteria
- [x] Unauthorized requests refused

## Files Changed
`apps/api/src/autopilot_api/security.py`, `routes/{auth,deps}.py`, `packages/client/`, `cli/setup.py`

## Testing
`./scripts/check.sh`: 258 passed, 4 skipped (3 real-Claude, 1 browser), portal build and type check ok. Real-Claude tests: 3 passed. Browser test: 1 passed.

## Completion Notes
Single owner. CLI token in a 0600 file, not the keychain. Five wrong passwords in five minutes block further tries.

## Related Notes
- [[Code-Map]] · [[Dashboard]]
