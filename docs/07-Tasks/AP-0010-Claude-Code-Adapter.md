---
id: AP-0010
title: Claude Code adapter
status: completed
priority: high
phase: M2
created: 2026-12-11
updated: 2026-12-11
dependencies: [AP-0003, AP-0004]
tags: [autopilot, task]
---

# AP-0010 — Claude Code adapter

## Objective
The provider interface implemented for Claude Code.

## Acceptance Criteria
- [x] Passes the provider contract tests
- [x] Timeout, cancel and usage limit classified

## Files Changed
`engine/providers/claude.py`, `test_claude_provider.py`, `test_provider_contract.py`

## Testing
Stub-driven tests in `check.sh`; one live test passed with Haiku.

## Completion Notes
Usage-limit and signed-out detection are based on stub output; real ones have not been observed. Session resume is refused. Repository instructions are not yet passed in (AP-0015).

## Related Notes
- [[Claude-Code-Integration]] · [[Dashboard]]
