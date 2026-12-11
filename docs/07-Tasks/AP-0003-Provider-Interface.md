---
id: AP-0003
title: Provider interface, fake provider and doctor
status: completed
priority: high
phase: M1
created: 2026-12-11
updated: 2026-12-11
dependencies: [AP-0002]
tags: [autopilot, task, providers]
---

# AP-0003 — Provider interface, fake provider and doctor

## Objective
The interface in ARCHITECTURE.md section 9, with a scripted fake and local diagnostics.

## Acceptance Criteria
- [x] Safe subprocess helper: argument list, stdin, env allowlist, timeout, process-group cancel, tested
- [x] Fake provider covers success, invalid output, usage limit, hang, crash
- [x] Reusable contract tests every adapter must pass
- [x] `ap doctor` reports install, version and sign-in per provider; a missing or broken one is a warning, not a crash
- [x] No account identifiers or tokens printed

## Files Changed
See [[Code-Map]].

## Testing
`./scripts/check.sh` on 2026-12-11: format, lint and mypy clean; 132 tests passed. `ap doctor` on this machine: claude signed in, codex broken link, git found, no container runtime, exit 0.

## Completion Notes
Codex sign-in detection is unverified and reports `unknown` unless the command succeeds. A child process that starts its own session can escape the group kill.

## Related Notes
- [[ADR-0003-Coding-CLI-Execution]] · [[Dashboard]]
