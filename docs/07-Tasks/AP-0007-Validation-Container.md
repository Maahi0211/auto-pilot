---
id: AP-0007
title: Validation container spike
status: completed
priority: high
phase: M1
created: 2026-12-11
updated: 2026-12-11
dependencies: [AP-0001]
tags: [autopilot, task]
---

# AP-0007 — Validation container spike

## Objective
Repository code can be run without reaching the host or the network.

## Acceptance Criteria
- [x] Tests run with no network
- [x] No host credentials, home folder or Docker socket
- [x] CPU, memory, process and time limits enforced

## Files Changed
`engine/docker.py`, `engine/sandbox.py`, `engine/tests/test_sandbox.py`

## Testing
All sandbox tests passed against `python:3.13-slim` on Docker 29.10.1.

## Completion Notes
Went beyond a spike: the module is reused by AP-0013. Gaps: no dependency-install step; no disk limit on the source copy; container escape is out of scope of these tests. Fixed during review: a Docker start failure was reported as a failed command.

## Related Notes
- [[Security-Architecture]] · [[Dashboard]]
