---
id: AP-0012
title: Workspace manager
status: completed
priority: high
phase: M2
created: 2026-12-11
updated: 2026-12-11
dependencies: [AP-0002]
tags: [autopilot, task]
---

# AP-0012 — Workspace manager

## Objective
Isolated per-run workspaces whose results can be validated and published exactly.

## Acceptance Criteria
- [x] Escape tests pass
- [x] Cleanup works

## Files Changed
`engine/workspace.py`, `test_workspace.py`, `test_pipeline.py`

## Testing
Workspace tests passed; pipeline passed with a scripted edit and with real Claude.

## Completion Notes
Design change recorded in [[ADR-0008-Workspace-Isolation]]. Retention timing belongs to the runner. Cloning private remotes needs credentials (M4). Diffs over 10 MB are refused.

## Related Notes
- [[Task-Execution]] · [[Dashboard]]
